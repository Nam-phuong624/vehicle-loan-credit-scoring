"""R-VN-01..03: thu nhập VND, vùng, thành thị/nông thôn."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from f88cs.synth.common import rank_pct, rule_rng


def lognormal_params(mean: float, p90_over_p10: float) -> tuple[float, float]:
    """(mu, sigma) của log-normal có trung bình và tỷ số P90/P10 cho trước."""
    sigma = np.log(p90_over_p10) / (norm.ppf(0.9) - norm.ppf(0.1))
    return float(np.log(mean) - sigma**2 / 2), float(sigma)


def income_vnd(income: pd.Series, mean: float, p90_over_p10: float) -> np.ndarray:
    """R-VN-01: ánh xạ phân vị, giữ nguyên thứ hạng thu nhập thật."""
    mu, sigma = lognormal_params(mean, p90_over_p10)
    return np.round(np.exp(mu + sigma * norm.ppf(rank_pct(income))), -3)


def region_table(rating_counts: dict[int, int], shares: dict[str, float], income: dict[str, float],
                 affinity: float, iterations: int = 500) -> pd.DataFrame:
    """Bảng số khách kỳ vọng [rating x vùng] khớp cả hai biên (iterative proportional fitting)."""
    regions = list(shares)
    z = np.array([income[r] for r in regions], dtype=float)
    z = (z - z.mean()) / z.std()
    ratings = sorted(rating_counts)
    direction = {1: 1.0, 2: 0.0, 3: -1.0}
    table = np.array([np.exp(affinity * direction[r] * z) for r in ratings])
    rows = np.array([rating_counts[r] for r in ratings], dtype=float)
    cols = np.array([shares[r] for r in regions], dtype=float)
    cols = cols / cols.sum() * rows.sum()
    for _ in range(iterations):
        table *= (cols / table.sum(axis=0))[None, :]
        table *= (rows / table.sum(axis=1))[:, None]
    return pd.DataFrame(table, index=ratings, columns=regions)


def largest_remainder(expected: np.ndarray, total: int) -> np.ndarray:
    """Làm tròn thành số nguyên mà vẫn đúng tổng."""
    counts = np.floor(expected).astype(int)
    short = total - counts.sum()
    counts[np.argsort(-(expected - counts), kind="stable")[:short]] += 1
    return counts


def assign_regions(rating: pd.Series, shares: dict[str, float], income: dict[str, float],
                   affinity: float, rng: np.random.Generator | None = None) -> np.ndarray:
    """R-VN-02: gán vùng theo tỷ trọng dân số, vùng giàu ưu tiên rating 1."""
    rng = rng or rule_rng("R-VN-02")
    rating = np.asarray(rating).astype(int)
    counts = {int(k): int(v) for k, v in zip(*np.unique(rating, return_counts=True))}
    table = region_table(counts, shares, income, affinity)
    out = np.empty(len(rating), dtype=object)
    for r, n in counts.items():
        labels = np.repeat(table.columns.to_numpy(), largest_remainder(table.loc[r].to_numpy(), n))
        rng.shuffle(labels)
        out[rating == r] = labels
    return out


def urban_flag(region: np.ndarray, density: pd.Series, urban_share: float,
               rng: np.random.Generator | None = None) -> np.ndarray:
    """R-VN-03: trong mỗi vùng, nhóm có mật độ dân cư cao nhất là thành thị."""
    rng = rng or rule_rng("R-VN-03")
    density = np.asarray(density, dtype=float)
    density = np.where(np.isnan(density), np.nanmedian(density), density)
    tiebreak = rng.random(len(density))
    out = np.zeros(len(density), dtype=int)
    for r in np.unique(region):
        idx = np.flatnonzero(region == r)
        order = idx[np.lexsort((tiebreak[idx], density[idx]))]
        n_urban = int(round(urban_share * len(idx)))
        if n_urban:
            out[order[-n_urban:]] = 1
    return out


def build_customers(app: pd.DataFrame, anchor) -> pd.DataFrame:
    """app: cột thật của hồ sơ; anchor: hàm id -> giá trị neo."""
    income = income_vnd(app["AMT_INCOME_TOTAL"], anchor("borrower_income_mean_vnd"),
                        anchor("gso_income_pc_2025_q5") / anchor("gso_income_pc_2025_q1"))
    region = assign_regions(app["REGION_RATING_CLIENT"], anchor("region_population_shares"),
                            anchor("region_income_pc_2025"), anchor("gen_region_affinity"))
    urban = urban_flag(region, app["REGION_POPULATION_RELATIVE"], anchor("urban_population_share_2024"))
    return pd.DataFrame({"SK_ID_CURR": app["SK_ID_CURR"].astype("int64"), "region_code": region.astype(str),
                         "urban_flag": urban, "income_vnd_month": income})
