"""R-OUT-05/06: mô hình thu hồi của khoản quá hạn từ 90 ngày.

Dùng chung cho bộ sinh kết cục và cho phần tính tổn thất kỳ vọng, để giá xe, tuổi xe, thời gian thu hồi và chi phí
cùng tác động tới LGD.

Nếu thu được xe:
    giá bán   = giá trị lúc vay x (1 - khấu hao)^(tháng / 12) x (1 - mức ép giá)
    thu ròng  = (giá bán - chi phí theo tỷ lệ - chi phí cố định), chiết khấu về thời điểm vỡ nợ, không âm
    thu hồi   = min(dư nợ, thu ròng)
Nếu không thu được xe: chỉ đòi được một phần dư nợ.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import gamma, norm

from f88cs import config

PARAM_IDS = [
    "repossession_success_rate", "liquidation_haircut", "motorbike_depreciation_annual", "car_depreciation_annual",
    "recovery_months_mean", "recovery_cost_ratio", "recovery_cost_fixed_motorbike_vnd", "recovery_cost_fixed_car_vnd",
    "recovery_unsecured_rate", "gen_haircut_dispersion", "gen_haircut_age_slope", "gen_haircut_reference_age",
    "strategy_funding_cost_annual",
]
MONTHS_SHAPE = 4.0   # phân phối gamma của số tháng thu hồi: lệch phải vừa phải
GRID = 9             # số điểm cầu phương cho mỗi nguồn nhiễu khi tính kỳ vọng


def base_params(anchor=config.anchor) -> dict:
    return {i: anchor(i) for i in PARAM_IDS}


def sale_price(value, is_car, age, months, haircut_z, params: dict) -> np.ndarray:
    depreciation = np.where(is_car, params["car_depreciation_annual"], params["motorbike_depreciation_annual"])
    haircut = (params["liquidation_haircut"]
               + params["gen_haircut_age_slope"] * (np.asarray(age) - params["gen_haircut_reference_age"])
               + params["gen_haircut_dispersion"] * haircut_z)
    return value * (1 - depreciation) ** (months / 12) * (1 - np.clip(haircut, 0.0, 0.9))


def recovered_if_seized(ead, value, is_car, age, months, haircut_z, params: dict) -> np.ndarray:
    price = sale_price(value, is_car, age, months, haircut_z, params)
    fixed = np.where(is_car, params["recovery_cost_fixed_car_vnd"], params["recovery_cost_fixed_motorbike_vnd"])
    net = np.maximum(price * (1 - params["recovery_cost_ratio"]) - fixed, 0.0)
    present = net / (1 + params["strategy_funding_cost_annual"]) ** (months / 12)
    return np.minimum(ead, present)


def simulate(ead, value, is_car, age, params: dict, rng: np.random.Generator) -> np.ndarray:
    """Số tiền thu hồi (quy về lúc vỡ nợ) của từng khoản nếu khoản đó lên 90+."""
    n = len(ead)
    seized = rng.random(n) < params["repossession_success_rate"]
    months = params["recovery_months_mean"] * rng.gamma(MONTHS_SHAPE, 1 / MONTHS_SHAPE, n)
    z = rng.standard_normal(n)
    with_vehicle = recovered_if_seized(ead, value, is_car, age, months, z, params)
    return np.floor(np.where(seized, with_vehicle, params["recovery_unsecured_rate"] * ead))


def expected_lgd(ead, value, is_car, age, params: dict) -> np.ndarray:
    """LGD kỳ vọng của từng khoản khi đã 90+: lấy trung bình trên lưới thời gian thu hồi và mức ép giá."""
    ead, value = np.asarray(ead, float), np.asarray(value, float)
    is_car, age = np.asarray(is_car, bool), np.asarray(age, float)
    levels = (np.arange(GRID) + 0.5) / GRID
    month_points = gamma.ppf(levels, MONTHS_SHAPE, scale=1 / MONTHS_SHAPE)
    month_points = params["recovery_months_mean"] * month_points / month_points.mean()
    z_points = norm.ppf(levels)
    total = np.zeros(len(ead))
    for months in month_points:
        for z in z_points:
            total += recovered_if_seized(ead, value, is_car, age, months, z, params)
    with_vehicle = total / (GRID * GRID)
    p = params["repossession_success_rate"]
    recovered = p * with_vehicle + (1 - p) * params["recovery_unsecured_rate"] * ead
    return np.clip(1 - recovered / ead, 0.0, 1.0)
