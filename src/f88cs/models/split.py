"""Chia application_train thành train/valid/holdout phân tầng theo nhãn, gắn 5 fold cho train.

Chạy: python -m f88cs.models.split
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, train_test_split

from f88cs import config
from f88cs.io import connect, write_json, write_parquet

HOLDOUT_SHARE = 0.20
VALID_SHARE = 0.15
N_FOLDS = 5


def make_splits(labelled: pd.DataFrame, test_ids: np.ndarray, seed: int) -> pd.DataFrame:
    """labelled: SK_ID_CURR, TARGET. Trả về SK_ID_CURR, split, fold."""
    data = labelled.sort_values("SK_ID_CURR").reset_index(drop=True)
    rest, holdout = train_test_split(data, test_size=HOLDOUT_SHARE, stratify=data["TARGET"], random_state=seed)
    train, valid = train_test_split(rest, test_size=VALID_SHARE / (1 - HOLDOUT_SHARE), stratify=rest["TARGET"],
                                    random_state=seed)
    train = train.sort_values("SK_ID_CURR")
    fold = np.full(len(train), -1)
    folds = StratifiedKFold(n_splits=N_FOLDS, shuffle=True, random_state=seed)
    for k, (_, idx) in enumerate(folds.split(train, train["TARGET"])):
        fold[idx] = k
    parts = [
        pd.DataFrame({"SK_ID_CURR": train["SK_ID_CURR"].to_numpy(), "split": "train", "fold": fold}),
        pd.DataFrame({"SK_ID_CURR": valid["SK_ID_CURR"].to_numpy(), "split": "valid", "fold": -1}),
        pd.DataFrame({"SK_ID_CURR": holdout["SK_ID_CURR"].to_numpy(), "split": "holdout", "fold": -1}),
        pd.DataFrame({"SK_ID_CURR": np.asarray(test_ids), "split": "test", "fold": -1}),
    ]
    out = pd.concat(parts, ignore_index=True).astype({"SK_ID_CURR": "int64", "fold": "int64"})
    return out.sort_values("SK_ID_CURR").reset_index(drop=True)


def summarize(splits: pd.DataFrame, labelled: pd.DataFrame, seed: int) -> dict:
    m = splits.merge(labelled, on="SK_ID_CURR", how="inner")
    return {
        "seed": seed,
        "counts": {k: int(v) for k, v in splits["split"].value_counts().items()},
        "target_rate": {k: float(v) for k, v in m.groupby("split")["TARGET"].mean().items()},
        "holdout_share_of_labelled": float((m["split"] == "holdout").mean()),
        "n_folds": N_FOLDS,
        "fold_target_rate": {str(k): float(v) for k, v in m[m.split == "train"].groupby("fold")["TARGET"].mean().items()},
    }


def render(s: dict) -> str:
    rows = "\n".join(
        f"| {k} | {s['counts'][k]:,} | {s['target_rate'][k]:.4f} |" for k in ("train", "valid", "holdout"))
    return f"""# Thiết kế kiểm định

Sinh bởi `python -m f88cs.models.split` (seed {s['seed']}); số liệu ở `reports/metrics/splits.json`.

| Tập | Số hồ sơ | Tỷ lệ xấu |
|---|---:|---:|
{rows}
| test (application_test, không có nhãn) | {s['counts']['test']:,} | - |

## Vai trò từng tập

- **train** ({s['n_folds']} fold phân tầng): fit binning, hồi quy, LightGBM, mô hình chuỗi; chọn biến chỉ trên tập này.
- **valid**: dừng sớm, chọn siêu tham số, hiệu chỉnh PD.
- **holdout**: chỉ để báo cáo hiệu năng và mô phỏng chiến lược duyệt. Không dùng để chọn bất cứ thứ gì trước đó.
- **test**: đo độ ổn định phân phối điểm (PSI).

## Vì sao không chia out-of-time

Chuẩn trong chấm điểm tín dụng là kiểm định out-of-time: huấn luyện trên hồ sơ cũ, kiểm trên hồ sơ mới hơn.
Home Credit **không cung cấp ngày nộp đơn**; mọi cột DAYS_* đều tính tương đối so với ngày nộp của chính hồ sơ đó,
nên không xếp được các hồ sơ theo thời gian. SK_ID_CURR cũng không được công bố là tăng theo thời gian.

Thay thế:

1. Holdout ngẫu nhiên phân tầng, giữ kín tới cuối.
2. application_test là một tập hồ sơ riêng do Home Credit cung cấp, dùng đo PSI so với train.
3. Kế hoạch giám sát hằng tháng khi triển khai (`reports/monitoring.md`).

Hệ quả: hiệu năng báo cáo ở đây **không đo được suy giảm theo thời gian** và nhiều khả năng lạc quan hơn thực tế.
"""


def load_labels() -> tuple[pd.DataFrame, np.ndarray]:
    con = connect(read_only=True)
    try:
        labelled = con.execute("SELECT SK_ID_CURR, TARGET FROM raw_application_train").df()
        test_ids = con.execute("SELECT SK_ID_CURR FROM raw_application_test ORDER BY 1").df()["SK_ID_CURR"].to_numpy()
    finally:
        con.close()
    return labelled, test_ids


def main() -> None:
    labelled, test_ids = load_labels()
    splits = make_splits(labelled, test_ids, config.seed())
    write_parquet(splits, config.PROC_DIR / "splits.parquet")
    summary = summarize(splits, labelled, config.seed())
    write_json(config.METRICS_DIR / "splits.json", summary)
    (config.REPORTS_DIR / "validation_design.md").write_text(render(summary), encoding="utf-8")
    print(summary["counts"], summary["target_rate"])


if __name__ == "__main__":
    main()
