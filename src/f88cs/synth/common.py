"""Hàm dùng chung cho hai lớp mô phỏng."""
from __future__ import annotations

import zlib

import numpy as np
import pandas as pd

from f88cs import config


def rule_rng(rule: str, seed: int | None = None) -> np.random.Generator:
    """Mỗi quy tắc có luồng ngẫu nhiên riêng, thêm quy tắc mới không làm đổi kết quả quy tắc cũ."""
    return np.random.default_rng([config.seed() if seed is None else seed, zlib.crc32(rule.encode())])


def rank_pct(values: pd.Series | np.ndarray) -> np.ndarray:
    """Phân vị (0, 1) theo hạng trung bình: giá trị bằng nhau nhận cùng phân vị."""
    s = pd.Series(np.asarray(values, dtype=float))
    return ((s.rank(method="average") - 0.5) / len(s)).to_numpy()
