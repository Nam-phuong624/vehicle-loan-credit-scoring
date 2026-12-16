"""R-LOAN-01..04: số tiền vay, LTV, kỳ hạn, lãi suất thực tế."""
from __future__ import annotations

import numpy as np
import pandas as pd

from f88cs.synth.common import rank_pct, rule_rng


def ltv_floor_factor(avg_ltv: float, max_ltv: float) -> float:
    """g_min sao cho LTV trung bình xấp xỉ avg_ltv khi g tăng tuyến tính từ g_min tới 1."""
    return float(np.clip(2 * avg_ltv / max_ltv - 1, 0.0, 1.0))


def requested_ltv(burden: pd.Series, max_ltv: float, g_min: float, noise: float,
                  rng: np.random.Generator | None = None) -> np.ndarray:
    """R-LOAN-02: áp lực nợ thật càng cao thì vay càng sát hạn mức."""
    rng = rng or rule_rng("R-LOAN-02")
    g = g_min + (1 - g_min) * rank_pct(burden)
    g = g * rng.uniform(1 - noise, 1 + noise, size=len(g))
    return max_ltv * np.minimum(g, 1.0)


def principal(ltv_goal: np.ndarray, value: np.ndarray, max_loan: float) -> np.ndarray:
    """R-LOAN-01: bị chặn bởi giá trị xe và hạn mức sản phẩm; làm tròn xuống nghìn đồng."""
    return np.minimum(np.floor(ltv_goal * value / 1000) * 1000, max_loan)


def term_months(credit: pd.Series, annuity: pd.Series, group: np.ndarray, lo: int, hi: int) -> np.ndarray:
    """R-LOAN-03: số kỳ thật của khoản vay, kẹp theo sản phẩm; thiếu thì lấy trung vị nhóm."""
    ratio = pd.Series(np.asarray(credit, float) / np.asarray(annuity, float))
    ratio = ratio.fillna(ratio.groupby(np.asarray(group)).transform("median"))
    return np.clip(np.round(ratio.to_numpy()), lo, hi).astype(int)


def apr_effective(kind: np.ndarray, term: np.ndarray, base: float, car_factor: float, term_slope: float,
                  noise: float, rng: np.random.Generator | None = None) -> np.ndarray:
    """R-LOAN-04: neo tại khoản xe máy 12 tháng; ô tô và kỳ hạn dài rẻ hơn."""
    rng = rng or rule_rng("R-LOAN-04")
    rate = base * np.where(kind == "car", car_factor, 1.0) * (1 + term_slope * (12 - term) / 24)
    return np.round(rate * rng.uniform(1 - noise, 1 + noise, size=len(rate)), 4)


def build_loans(app: pd.DataFrame, collateral: pd.DataFrame, anchor) -> pd.DataFrame:
    max_ltv = anchor("f88_max_ltv")
    kind = collateral["collateral_type"].to_numpy()
    value = collateral["market_value_vnd"].to_numpy()
    goal = requested_ltv(app["AMT_CREDIT"] / app["AMT_INCOME_TOTAL"], max_ltv,
                         ltv_floor_factor(anchor("f88_avg_ltv"), max_ltv), anchor("gen_ltv_noise"))
    amount = principal(goal, value, anchor("f88_max_loan_vnd"))
    term = term_months(app["AMT_CREDIT"], app["AMT_ANNUITY"], kind,
                       anchor("f88_term_min_months"), anchor("f88_term_max_months"))
    apr = apr_effective(kind, term, anchor("f88_effective_rate_example"), anchor("gen_apr_car_factor"),
                        anchor("gen_apr_term_slope"), anchor("gen_apr_noise"))
    return pd.DataFrame({"SK_ID_CURR": app["SK_ID_CURR"].astype("int64"), "principal_vnd": amount,
                         "term_months": term, "ltv": amount / value, "apr_effective": apr})
