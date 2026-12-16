"""GRU trên chuỗi các kỳ trả góp trước đây; so với LightGBM và bản blend.

Chạy: python -m f88cs.models.sequence
Cần: pip install -r requirements-deep.txt
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LogisticRegression
from torch import nn

from f88cs import config
from f88cs.io import connect, read_json, write_json, write_parquet
from f88cs.models import data
from f88cs.models.metrics import auc

MAX_LEN = 50
STEP_FEATURES = ["days_late", "days_early", "paid_ratio", "underpaid", "log_due", "age_years"]
HIDDEN = 48
BATCH = 512
MAX_EPOCHS = 12
PATIENCE = 2
LR = 3e-3
KEEP_MIN_GAIN = 0.003

STEPS_SQL = """
WITH instalment AS (
    SELECT SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER,
           max(DAYS_INSTALMENT) AS due_day, max(AMT_INSTALMENT) AS due_amount,
           max(DAYS_ENTRY_PAYMENT) AS paid_day, coalesce(sum(AMT_PAYMENT), 0) AS paid_amount
    FROM raw_installments_payments
    GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER
),
ranked AS (
    SELECT *, row_number() OVER (PARTITION BY SK_ID_CURR
        ORDER BY due_day DESC, SK_ID_PREV DESC, NUM_INSTALMENT_NUMBER DESC, NUM_INSTALMENT_VERSION DESC) AS recency
    FROM instalment
)
SELECT SK_ID_CURR, recency,
       CAST(least(greatest(coalesce(paid_day - due_day, 0), 0), 180) / 30 AS FLOAT) AS days_late,
       CAST(least(greatest(coalesce(due_day - paid_day, 0), 0), 90) / 30 AS FLOAT) AS days_early,
       CAST(least(coalesce(paid_amount / nullif(due_amount, 0), 1), 2) AS FLOAT) AS paid_ratio,
       CAST(paid_amount < 0.99 * due_amount AS FLOAT) AS underpaid,
       CAST(ln(1 + greatest(due_amount, 0)) / 10 AS FLOAT) AS log_due,
       CAST(-due_day / 365.0 AS FLOAT) AS age_years
FROM ranked
WHERE recency <= {max_len}
"""


def to_tensor(steps: pd.DataFrame, ids: np.ndarray, max_len: int = MAX_LEN) -> tuple[np.ndarray, np.ndarray]:
    """Mảng [khách, bước, biến] căn trái theo thời gian (kỳ cũ trước) và độ dài thật.

    ids phải tăng dần. recency = 1 là kỳ gần nhất, nằm ở cuối chuỗi.
    """
    row = np.searchsorted(ids, steps["SK_ID_CURR"].to_numpy())
    length = np.zeros(len(ids), dtype=np.int64)
    np.maximum.at(length, row, steps["recency"].to_numpy())
    col = length[row] - steps["recency"].to_numpy()
    x = np.zeros((len(ids), max_len, len(STEP_FEATURES)), dtype=np.float32)
    x[row, col] = steps[STEP_FEATURES].to_numpy(dtype=np.float32)
    return x, length


class SequenceNet(nn.Module):
    def __init__(self, n_features: int, hidden: int = HIDDEN):
        super().__init__()
        self.gru = nn.GRU(n_features, hidden, batch_first=True)
        self.head = nn.Sequential(nn.Linear(hidden * 3 + 1, 64), nn.ReLU(), nn.Dropout(0.2), nn.Linear(64, 1))

    def forward(self, x: torch.Tensor, length: torch.Tensor) -> torch.Tensor:
        out, _ = self.gru(x)
        steps = torch.arange(x.shape[1])[None, :]
        mask = (steps < length[:, None]).unsqueeze(-1)
        last = out[torch.arange(len(x)), length - 1]
        mean = (out * mask).sum(1) / length[:, None]
        peak = out.masked_fill(~mask, -1e9).max(1).values
        size = torch.log1p(length.float())[:, None] / 4
        return self.head(torch.cat([last, mean, peak, size], dim=1)).squeeze(1)


def predict(net: nn.Module, x: torch.Tensor, length: torch.Tensor, idx: np.ndarray, batch: int = 4096) -> np.ndarray:
    net.eval()
    out = []
    with torch.no_grad():
        for start in range(0, len(idx), batch):
            b = idx[start:start + batch]
            n = int(length[b].max())
            out.append(torch.sigmoid(net(x[b, :n], length[b])).numpy())
    return np.concatenate(out) if out else np.empty(0)


def fit_one(x: torch.Tensor, length: torch.Tensor, y: np.ndarray, fit_idx: np.ndarray, valid_idx: np.ndarray,
            seed: int, max_epochs: int = MAX_EPOCHS, patience: int = PATIENCE, batch: int = BATCH):
    """Dừng sớm theo AUC trên valid; trả về mô hình tốt nhất."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    net = SequenceNet(x.shape[2])
    opt = torch.optim.AdamW(net.parameters(), lr=LR, weight_decay=1e-4)
    loss_fn = nn.BCEWithLogitsLoss()
    target = torch.from_numpy(y.astype(np.float32))
    best, best_state, wait = -np.inf, None, 0
    for epoch in range(max_epochs):
        net.train()
        order = rng.permutation(fit_idx)
        for start in range(0, len(order), batch):
            b = torch.from_numpy(order[start:start + batch])
            n = int(length[b].max())
            opt.zero_grad()
            loss = loss_fn(net(x[b, :n], length[b]), target[b])
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
        score = auc(y[valid_idx], predict(net, x, length, valid_idx))
        if score > best:
            best, wait = score, 0
            best_state = {k: v.clone() for k, v in net.state_dict().items()}
        else:
            wait += 1
            if wait > patience:
                break
    net.load_state_dict(best_state)
    return net, best, epoch + 1


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def blend(p_lgbm: np.ndarray, p_seq: np.ndarray, has_seq: np.ndarray, y: np.ndarray, fit: np.ndarray):
    """Hồi quy logistic trên hai logit, fit trên tập chỉ định (valid)."""
    z = np.column_stack([logit(p_lgbm), logit(p_seq), has_seq.astype(float)])
    model = LogisticRegression(max_iter=1000).fit(z[fit], y[fit])
    return model.predict_proba(z)[:, 1], model


def decide(auc_blend: float, auc_base: float, min_gain: float = KEEP_MIN_GAIN) -> str:
    return "KEEP" if auc_blend - auc_base >= min_gain else "DROP"


def main() -> None:
    start = time.time()
    seed = config.seed()
    torch.manual_seed(seed)
    torch.set_num_threads(8)
    torch.use_deterministic_algorithms(True)

    frame = data.load_frame([])
    ids = frame["SK_ID_CURR"].to_numpy()
    con = connect(read_only=True)
    try:
        steps = con.execute(STEPS_SQL.format(max_len=MAX_LEN)).df()
    finally:
        con.close()
    steps = steps[steps["SK_ID_CURR"].isin(ids)]
    x_np, length_np = to_tensor(steps, ids)
    del steps
    has_seq = length_np > 0
    x, length = torch.from_numpy(x_np), torch.from_numpy(length_np)

    y = frame["TARGET"].fillna(0).to_numpy().astype(int)
    train, valid = data.part(frame, "train"), data.part(frame, "valid")
    fold = frame["fold"].to_numpy()
    valid_idx = np.flatnonzero(valid & has_seq)
    other_idx = np.flatnonzero(~train & has_seq)

    # không có lịch sử trả góp thì dùng tỷ lệ xấu của nhóm đó trên train
    p_seq = np.full(len(frame), y[train & ~has_seq].mean())
    p_seq[~train & has_seq] = 0.0
    folds = sorted(np.unique(fold[train]))
    epochs = []
    for k in folds:
        fit_idx = np.flatnonzero(train & (fold != k) & has_seq)
        held_idx = np.flatnonzero(train & (fold == k) & has_seq)
        net, best, n_epochs = fit_one(x, length, y, fit_idx, valid_idx, seed + int(k))
        p_seq[held_idx] = predict(net, x, length, held_idx)
        p_seq[other_idx] += predict(net, x, length, other_idx) / len(folds)
        epochs.append(n_epochs)
        print(f"fold {k}: {n_epochs} epoch, AUC valid {best:.4f}, {(time.time() - start) / 60:.1f} phút")

    p_lgbm = pd.read_parquet(config.PROC_DIR / "scores_lgbm.parquet").set_index("SK_ID_CURR").loc[ids, "pd"].to_numpy()
    p_blend, model = blend(p_lgbm, p_seq, has_seq, y, valid)

    write_parquet(pd.DataFrame({"SK_ID_CURR": ids, "split": frame["split"], "pd_seq": p_seq, "pd_blend": p_blend}),
                  config.PROC_DIR / "scores_sequence.parquet")
    hold = data.part(frame, "holdout")
    a_seq, a_lgbm, a_blend = (auc(y[hold], p[hold]) for p in (p_seq, p_lgbm, p_blend))
    result = {
        "auc_holdout_seq": a_seq, "auc_holdout_lgbm": a_lgbm, "auc_holdout_blend": a_blend,
        "blend_gain": a_blend - a_lgbm, "keep_min_gain": KEEP_MIN_GAIN, "decision": decide(a_blend, a_lgbm),
        "blend_coef": model.coef_[0].tolist(), "blend_intercept": float(model.intercept_[0]),
        "max_len": MAX_LEN, "epochs": epochs, "share_with_history": float(has_seq.mean()),
        "auc_holdout_seq_with_history": auc(y[hold & has_seq], p_seq[hold & has_seq]),
    }
    write_json(config.METRICS_DIR / "sequence.json", result)
    (config.REPORTS_DIR / "sequence_model.md").write_text(
        render(result, read_json(config.METRICS_DIR / "lgbm.json")), encoding="utf-8")
    print(result)
    print(f"{(time.time() - start) / 60:.1f} phút")


def render(r: dict, lgbm: dict) -> str:
    verdict = ("Giữ: blend được dùng làm ứng viên mô hình cuối." if r["decision"] == "KEEP" else
               "Bỏ: mức tăng không đủ bù chi phí vận hành và giải thích thêm một mô hình chuỗi.")
    return f"""# Mô hình chuỗi trên lịch sử trả góp

Sinh bởi `python -m f88cs.models.sequence`; số liệu ở `reports/metrics/sequence.json`.

## Thiết kế

- Đầu vào: tối đa {r['max_len']} kỳ trả góp gần nhất của mỗi khách (đã cộng các lần trả trong cùng kỳ), mỗi kỳ gồm
  số ngày trễ, số ngày sớm, tỷ lệ trả, cờ trả thiếu, số tiền kỳ (log) và độ cũ.
- {r['share_with_history']:.1%} hồ sơ có lịch sử; còn lại nhận tỷ lệ xấu của nhóm không có lịch sử trên train.
- GRU một lớp, 5 fold như LightGBM, dừng sớm trên valid, chạy CPU.
- Blend: hồi quy logistic trên logit LightGBM và logit GRU, fit trên valid.

## Kết quả trên holdout

| Mô hình | AUC |
|---|---:|
| GRU (chỉ lịch sử trả góp) | {r['auc_holdout_seq']:.4f} |
| LightGBM | {r['auc_holdout_lgbm']:.4f} |
| Blend | {r['auc_holdout_blend']:.4f} |

## Quyết định: {r['decision']}

Luật đặt trước: giữ nếu blend hơn LightGBM ít nhất {r['keep_min_gain']}. Thực tế chênh {r['blend_gain']:.4f}.
{verdict}

LightGBM đã dùng các biến tổng hợp thủ công từ cùng bảng này (tỷ lệ trễ, số ngày trễ 6 kỳ gần nhất...), nên phần
thông tin mà mô hình chuỗi thêm được là phần các tổng hợp đó bỏ sót. AUC cross-validation LightGBM: {lgbm['cv_auc_mean']:.4f}.

## Hạn chế

- Chưa thử Transformer, chưa thêm chuỗi POS/bureau_balance, chưa dò siêu tham số rộng.
- {sum(e >= MAX_EPOCHS for e in r['epochs'])}/{len(r['epochs'])} fold chạy hết trần {MAX_EPOCHS} epoch, nên AUC riêng của GRU có thể còn tăng nếu huấn luyện lâu hơn.
- Kết luận chỉ áp dụng cho cấu hình này, không phải cho mọi kiến trúc chuỗi.
"""


if __name__ == "__main__":
    main()
