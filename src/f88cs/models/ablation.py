"""Mô hình còn lại gì nếu không có điểm đánh giá từ bên ngoài (EXT_SOURCE).

Đơn vị cho vay thực tế khó có các điểm này, nên huấn luyện lại LightGBM không dùng chúng, cùng tham số và cùng cách chia.

Chạy: python -m f88cs.models.ablation
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from f88cs import config
from f88cs.io import read_json, write_json, write_parquet
from f88cs.models import data, lgbm
from f88cs.models.metrics import approval_at_bad_rate, auc, ks

REFERENCE_BAD_RATES = [0.03, 0.06]


def bad_rate_targets() -> list[float]:
    """Hai mốc tham chiếu và tỷ lệ xấu của ngưỡng đang đề xuất."""
    recommended = read_json(config.METRICS_DIR / "strategy.json")["bad_rate"]
    return sorted(REFERENCE_BAD_RATES + [recommended])


def is_external(name: str) -> bool:
    return "ext_source" in name.lower()


def holdout_summary(y: np.ndarray, risk: np.ndarray, targets: list[float]) -> dict:
    value = auc(y, risk)
    return {"auc": value, "gini": 2 * value - 1, "ks": ks(y, risk),
            "approval_at_bad_rate": {f"{t:.4f}": approval_at_bad_rate(y, risk, t) for t in targets}}


def render(r: dict) -> str:
    full, without = r["full"], r["without_external"]
    rows = "\n".join(
        f"| Tỷ lệ duyệt khi nợ xấu tối đa {float(t):.2%} | {full['approval_at_bad_rate'][t]:.1%} | "
        f"{without['approval_at_bad_rate'][t]:.1%} |" for t in full["approval_at_bad_rate"])
    top = "\n".join(f"| {f['feature']} | {f['mean_abs_shap']:.3f} |" for f in r["top_features_without_external"])
    return f"""# Mô hình không dùng điểm đánh giá bên ngoài

Sinh bởi `python -m f88cs.models.ablation`; số liệu ở `reports/metrics/ablation.json`.

Bỏ {len(r['removed_features'])} biến dẫn xuất từ `EXT_SOURCE` ({r['n_features_without_external']} biến còn lại), giữ nguyên
tham số, seed và cách chia. Số dưới đây tính trên holdout.

| Chỉ số | Đủ biến | Không có điểm ngoài |
|---|---:|---:|
| AUC | {full['auc']:.4f} | {without['auc']:.4f} |
| Gini | {full['gini']:.4f} | {without['gini']:.4f} |
| KS | {full['ks']:.4f} | {without['ks']:.4f} |
{rows}

AUC giảm {r['auc_drop']:.4f}. Đây là phần sức mạnh mà đơn vị không có các điểm này sẽ không có được từ cùng dữ liệu; muốn
bù lại phải tìm nguồn thông tin khác.

## Biến đứng đầu khi không có điểm ngoài

| Biến | Trung bình trị tuyệt đối SHAP |
|---|---:|
{top}

## Giới hạn

- Các biến còn lại vẫn gồm lịch sử tín dụng ở nơi khác và lịch sử vay tại Home Credit, khách vay lần đầu sẽ có ít hơn.
- Không dò lại siêu tham số cho tập biến nhỏ hơn.
"""


def main() -> None:
    start = time.time()
    seed = config.seed()
    every = data.feature_names()
    kept = [f for f in every if not is_external(f)]
    frame = data.load_frame(kept)
    models, preds, fold_auc = lgbm.train_cv(frame, kept, seed)
    write_parquet(pd.DataFrame({"SK_ID_CURR": frame["SK_ID_CURR"], "split": frame["split"], "pd": preds}),
                  config.PROC_DIR / "scores_no_external.parquet")

    hold = data.part(frame, "holdout")
    y = frame.loc[hold, "TARGET"].to_numpy().astype(int)
    full = pd.read_parquet(config.PROC_DIR / "scores_lgbm.parquet").set_index("SK_ID_CURR")
    full_risk = full.loc[frame.loc[hold, "SK_ID_CURR"], "pd"].to_numpy()
    targets = bad_rate_targets()
    sample = frame.loc[hold, kept].sample(n=min(lgbm.SHAP_SAMPLE, int(hold.sum())), random_state=seed)
    result = {
        "removed_features": [f for f in every if is_external(f)],
        "n_features_without_external": len(kept),
        "full": holdout_summary(y, full_risk, targets),
        "without_external": holdout_summary(y, preds[hold], targets),
        "cv_auc_mean_without_external": float(np.mean(fold_auc)),
        "top_features_without_external": lgbm.shap_importance(models, sample).head(10).to_dict("records"),
    }
    result["auc_drop"] = result["full"]["auc"] - result["without_external"]["auc"]
    assert abs(result["full"]["auc"] - read_json(config.METRICS_DIR / "lgbm.json")["auc_holdout"]) < 1e-9
    write_json(config.METRICS_DIR / "ablation.json", result)
    (config.REPORTS_DIR / "ablation_external_score.md").write_text(render(result), encoding="utf-8")
    print({"full": result["full"], "without_external": result["without_external"]})
    print(f"{(time.time() - start) / 60:.1f} phút")


if __name__ == "__main__":
    main()
