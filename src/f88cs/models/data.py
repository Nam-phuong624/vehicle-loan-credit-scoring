"""Nạp bảng đặc trưng kèm tập chia và nhãn; danh sách biến được phép dùng cho mô hình PD."""
from __future__ import annotations

import numpy as np
import pandas as pd

from f88cs import config
from f88cs.io import connect

# Biến nhạy cảm, không đưa vào quyết định tín dụng.
EXCLUDED = ["CODE_GENDER"]


def feature_names(include_syn: bool = False) -> list[str]:
    """Biến theo từ điển. Mặc định chỉ biến thật: biến syn_ chỉ là hàm của biến thật cộng nhiễu."""
    d = pd.read_csv(config.DOCS_DIR / "feature_dictionary.csv")
    if not include_syn:
        d = d[d["origin"] == "REAL"]
    return [f for f in d["feature"] if f not in EXCLUDED]


def load_frame(features: list[str]) -> pd.DataFrame:
    """SK_ID_CURR, split, fold, TARGET (NaN ở test) + các biến yêu cầu, sắp theo khóa."""
    feats = pd.read_parquet(config.PROC_DIR / "features.parquet", columns=["SK_ID_CURR", *features])
    for col in feats.columns[1:]:
        if feats[col].dtype.kind in "fiu" or str(feats[col].dtype) in ("Int64", "Int32", "boolean"):
            feats[col] = feats[col].astype("float32")
        else:
            feats[col] = feats[col].astype("category")
    splits = pd.read_parquet(config.PROC_DIR / "splits.parquet")
    con = connect(read_only=True)
    try:
        labels = con.execute("SELECT SK_ID_CURR, TARGET FROM raw_application_train").df()
    finally:
        con.close()
    labels = splits.merge(labels, on="SK_ID_CURR", how="left")
    out = labels.merge(feats, on="SK_ID_CURR", how="left", validate="one_to_one")
    return out.sort_values("SK_ID_CURR").reset_index(drop=True)


def part(frame: pd.DataFrame, split: str) -> np.ndarray:
    return (frame["split"] == split).to_numpy()
