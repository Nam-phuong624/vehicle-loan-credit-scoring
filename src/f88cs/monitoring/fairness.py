"""So kết quả mô hình giữa các nhóm khách trên holdout, ở ngưỡng duyệt đề xuất.

Chạy: python -m f88cs.monitoring.fairness
Giới tính không phải biến đầu vào; ở đây chỉ dùng để kiểm tra đầu ra.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from f88cs import config
from f88cs.io import read_json, write_json
from f88cs.models import data
from f88cs.models.metrics import auc


def age_band(days_birth: pd.Series) -> pd.Series:
    years = -days_birth / 365.25
    return pd.cut(years, [0, 30, 45, 200], right=False, labels=["duoi_30", "30_44", "tu_45"]).astype(str)


def group_stats(frame: pd.DataFrame, group: str, cutoff: float, min_n: int = 500) -> dict:
    """frame: TARGET, pd_final, score_final và cột nhóm. Bỏ nhóm quá nhỏ."""
    out = {}
    for name, g in frame.groupby(group):
        if len(g) < min_n:
            continue
        approved = g["score_final"] >= cutoff
        good = g["TARGET"] == 0
        out[str(name)] = {
            "n": int(len(g)),
            "observed_bad_rate": float(g["TARGET"].mean()),
            "mean_pd": float(g["pd_final"].mean()),
            "approval_rate": float(approved.mean()),
            "good_customers_rejected": float((~approved[good]).mean()),
            "auc": auc(g["TARGET"], g["pd_final"]) if g["TARGET"].nunique() == 2 else float("nan"),
        }
    return out


def approval_ratio(stats: dict) -> float:
    """Tỷ lệ duyệt thấp nhất chia cho cao nhất giữa các nhóm."""
    rates = np.array([v["approval_rate"] for v in stats.values()])
    return float(rates.min() / rates.max())


def main() -> None:
    cutoff = read_json(config.METRICS_DIR / "strategy.json")["recommended_cutoff"]
    scores = pd.read_parquet(config.PROC_DIR / "pd_final.parquet", columns=["SK_ID_CURR", "pd_final", "score_final"])
    frame = data.load_frame(["CODE_GENDER", "DAYS_BIRTH"]).merge(scores, on="SK_ID_CURR")
    frame = frame[frame["split"] == "holdout"].copy()
    frame["gender"] = frame["CODE_GENDER"].astype(str)
    frame["age_band"] = age_band(frame["DAYS_BIRTH"])
    result = {"cutoff": cutoff}
    for group in ("gender", "age_band"):
        stats = group_stats(frame, group, cutoff)
        result[group] = stats
        result[f"{group}_approval_ratio"] = approval_ratio(stats)
    write_json(config.METRICS_DIR / "fairness.json", result)
    print(result)


if __name__ == "__main__":
    main()
