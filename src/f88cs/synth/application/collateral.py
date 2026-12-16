"""R-COL-01..05: tài sản bảo đảm (xe máy/ô tô)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from f88cs.synth.common import rank_pct, rule_rng

SEGMENTS = {"motorbike": ["economy", "mid", "premium"], "car": ["A", "B", "C_SUV"]}


def collateral_type(owns_car: pd.Series, p_car: float, rng: np.random.Generator | None = None) -> np.ndarray:
    """R-COL-01: chỉ khách có ô tô thật mới có thể cầm ô tô."""
    rng = rng or rule_rng("R-COL-01")
    owns = np.asarray(owns_car) == "Y"
    return np.where(owns & (rng.random(len(owns)) < p_car), "car", "motorbike")


def vehicle_age(kind: np.ndarray, own_car_age: pd.Series, income: pd.Series, motorbike_cap: float,
                rng: np.random.Generator | None = None) -> np.ndarray:
    """R-COL-02: ô tô dùng tuổi xe thật; phần còn lại lấy mẫu trong cùng thập phân vị thu nhập."""
    rng = rng or rule_rng("R-COL-02")
    age = np.asarray(own_car_age, dtype=float)
    decile = np.minimum((rank_pct(income) * 10).astype(int), 9)
    known = age[~np.isnan(age)]
    out = np.full(len(age), np.nan)
    real_car = (kind == "car") & ~np.isnan(age)
    out[real_car] = age[real_car]
    for d in range(10):
        pool = age[(decile == d) & ~np.isnan(age)]
        for is_car, cap in ((True, np.inf), (False, motorbike_cap)):
            idx = np.flatnonzero((decile == d) & ((kind == "car") == is_car) & np.isnan(out))
            if len(idx):
                values = pool[pool <= cap]
                out[idx] = rng.choice(values if len(values) else known[known <= cap], size=len(idx))
    return out


def vehicle_segment(kind: np.ndarray, income: np.ndarray, moto_cuts: list[float], car_cuts: list[float],
                    noise_share: float, rng: np.random.Generator | None = None) -> np.ndarray:
    """R-COL-03: phân khúc theo phân vị thu nhập, một phần lệch sang phân khúc kề."""
    rng = rng or rule_rng("R-COL-03")
    level = np.zeros(len(kind), dtype=int)
    car = kind == "car"
    level[~car] = np.searchsorted(moto_cuts, rank_pct(income)[~car], side="right")
    if car.any():
        level[car] = np.searchsorted(car_cuts, rank_pct(np.asarray(income)[car]), side="right")
    shift = np.where(rng.random(len(kind)) < noise_share, rng.choice([-1, 1], size=len(kind)), 0)
    # ở hai đầu, lệch ra ngoài được đổi chiều vào trong
    shift = np.where(((level == 0) & (shift == -1)) | ((level == 2) & (shift == 1)), -shift, shift)
    level = level + shift
    out = np.empty(len(kind), dtype=object)
    for t, names in SEGMENTS.items():
        mask = kind == t
        out[mask] = np.array(names, dtype=object)[level[mask]]
    return out


def new_price(segment: np.ndarray, moto_prices: dict, car_prices: dict, noise: float,
              rng: np.random.Generator | None = None) -> np.ndarray:
    """R-COL-04: giá niêm yết phân khúc x U(1 - noise, 1 + noise)."""
    rng = rng or rule_rng("R-COL-04")
    prices = {**moto_prices, **car_prices}
    base = np.array([prices[s] for s in segment], dtype=float)
    return np.round(base * rng.uniform(1 - noise, 1 + noise, size=len(base)), -3)


def market_value(kind: np.ndarray, price: np.ndarray, age: np.ndarray, moto_dep: float, car_dep: float,
                 condition_min: float, floor: float, rng: np.random.Generator | None = None) -> np.ndarray:
    """R-COL-05: khấu hao số dư giảm dần, có sàn giá trị còn lại."""
    rng = rng or rule_rng("R-COL-05")
    dep = np.where(kind == "car", car_dep, moto_dep)
    remaining = (1 - dep) ** age * rng.uniform(condition_min, 1.0, size=len(price))
    return np.round(price * np.maximum(remaining, floor), -3)


def build_collateral(app: pd.DataFrame, customers: pd.DataFrame, anchor) -> pd.DataFrame:
    income = customers["income_vnd_month"].to_numpy()
    kind = collateral_type(app["FLAG_OWN_CAR"], anchor("p_car_collateral_given_owner"))
    age = vehicle_age(kind, app["OWN_CAR_AGE"], app["AMT_INCOME_TOTAL"], anchor("gen_motorbike_age_cap"))
    segment = vehicle_segment(kind, income, anchor("gen_motorbike_segment_cuts"), anchor("gen_car_segment_cuts"),
                              anchor("gen_segment_noise_share"))
    price = new_price(segment, anchor("motorbike_new_price_segments"), anchor("car_new_price_segments"),
                      anchor("gen_price_noise"))
    value = market_value(kind, price, age, anchor("motorbike_depreciation_annual"),
                         anchor("car_depreciation_annual"), anchor("gen_condition_min"),
                         anchor("gen_residual_value_floor"))
    return pd.DataFrame({"SK_ID_CURR": app["SK_ID_CURR"].astype("int64"), "collateral_type": kind.astype(str),
                         "vehicle_segment": segment.astype(str), "vehicle_age_years": age,
                         "new_price_vnd": price, "market_value_vnd": value})
