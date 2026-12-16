"""Kịch bản tệp khách rủi ro cao hơn Home Credit.

Cách làm: tăng trọng số khách xấu thật sao cho tỷ lệ xấu đạt mức đặt ra (tương đương nhân odds vỡ nợ của mọi hồ sơ
với cùng một hệ số), rồi tính lại trên kết cục thật. Không cần dự báo của mô hình nào để chấm mô hình.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from f88cs import config
from f88cs.strategy import cutoff as strategy

RECOVERY_IDS = [
    "repossession_success_rate", "liquidation_haircut", "motorbike_depreciation_annual", "car_depreciation_annual",
    "recovery_months_mean", "recovery_cost_ratio", "recovery_cost_fixed_motorbike_vnd", "recovery_cost_fixed_car_vnd",
    "recovery_unsecured_rate",
]


def weights(bad: np.ndarray, target: float) -> np.ndarray:
    """Trọng số 1 cho khách tốt, k cho khách xấu để tỷ lệ xấu có trọng số bằng target."""
    base = bad.mean()
    k = (target / (1 - target)) / (base / (1 - base))
    return np.where(bad == 1, k, 1.0)


def realised(loans: pd.DataFrame, profile: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Doanh thu, tổn thất, lợi nhuận theo kết cục thật (PD thay bằng nhãn 0/1)."""
    return strategy.economics(loans.assign(pd=loans["bad"].astype(float)), profile, params)


def portfolio(money: pd.DataFrame, w: np.ndarray, mask: np.ndarray) -> dict:
    """Tổng lợi nhuận quy về cùng số hồ sơ nộp đơn và tổn thất mỗi năm trên dư nợ của nhóm mask."""
    scale = len(w) / w.sum()
    chosen = w[mask]
    balance = float((chosen * money["balance_years_vnd"].to_numpy()[mask]).sum())
    loss = float((chosen * money["expected_loss_vnd"].to_numpy()[mask]).sum())
    return {"profit_vnd": float((chosen * money["expected_profit_vnd"].to_numpy()[mask]).sum() * scale),
            "annual_loss_rate": loss / balance if balance else 0.0}


def best_cutoff(loans: pd.DataFrame, money: pd.DataFrame, w: np.ndarray, cutoffs: list[int]) -> int:
    score = loans["score"].to_numpy()
    profits = [portfolio(money, w, score >= c)["profit_vnd"] for c in cutoffs]
    return int(cutoffs[int(np.argmax(profits))])


def same_share_by(risk: np.ndarray, w: np.ndarray, share: float) -> np.ndarray:
    """Duyệt từ rủi ro thấp lên tới khi đủ tỷ lệ (tính theo trọng số)."""
    order = np.argsort(risk, kind="stable")
    cumulative = np.cumsum(w[order]) / w.sum()
    out = np.zeros(len(w), dtype=bool)
    out[order[cumulative <= share + 1e-12]] = True
    return out


def row(parts: dict, profiles: dict, params: dict, cutoffs: list[int], target: float, recommended: int) -> dict:
    money = {name: realised(loans, profiles["base"], params["base"]) for name, loans in parts.items()}
    bad = {name: loans["bad"].to_numpy(int) for name, loans in parts.items()}
    cutoff = best_cutoff(parts["valid"], money["valid"], weights(bad["valid"], target), cutoffs)

    loans, y = parts["holdout"], bad["holdout"]
    w = weights(y, target)
    score = loans["score"].to_numpy()
    approved = score >= cutoff
    share = float(w[approved].sum() / w.sum())
    everyone = np.ones(len(y), dtype=bool)
    adverse = realised(loans, profiles["adverse"], params["adverse"])
    return {
        "bad_rate": float(target), "share_90": float(params["base"]["gen_share_90_among_bad"]), "cutoff": cutoff,
        "approval_rate": share, "bad_rate_approved": float((w * y)[approved].sum() / w[approved].sum()),
        "profit_vnd": portfolio(money["holdout"], w, approved)["profit_vnd"],
        "annual_loss_rate_approved": portfolio(money["holdout"], w, approved)["annual_loss_rate"],
        "annual_loss_rate_all": portfolio(money["holdout"], w, everyone)["annual_loss_rate"],
        "profit_at_recommended_vnd": portfolio(money["holdout"], w, score >= recommended)["profit_vnd"],
        "profit_recovery_adverse_vnd": portfolio(adverse, w, approved)["profit_vnd"],
        "profit_scorecard_vnd": portfolio(money["holdout"], w,
                                          same_share_by(loans["pd_scorecard"].to_numpy(), w, share))["profit_vnd"],
    }


def bad_rate_for_loss(loans: pd.DataFrame, money: pd.DataFrame, target_loss: float, top: float = 0.9) -> float | None:
    """Tỷ lệ xấu làm tổn thất mỗi năm (duyệt tất cả) bằng target_loss; None nếu tới top vẫn chưa đủ."""
    y = loans["bad"].to_numpy(int)
    everyone = np.ones(len(y), dtype=bool)

    def loss(level: float) -> float:
        return portfolio(money, weights(y, level), everyone)["annual_loss_rate"]

    low, high = float(y.mean()), top
    if loss(high) < target_loss:
        return None
    for _ in range(50):
        mid = (low + high) / 2
        low, high = (mid, high) if loss(mid) < target_loss else (low, mid)
    return float(high)


def run(parts: dict, outcomes: pd.DataFrame, cutoffs: list[int], base: dict, recommended: int) -> dict:
    anchors = config.anchors()
    adverse = {i: anchors[i][strategy.ADVERSE[i]] for i in RECOVERY_IDS}
    shares = [base["gen_share_90_among_bad"], config.anchor("scenario_share_90_high")]
    actual = float(parts["holdout"]["bad"].mean())
    f88 = config.anchor("f88_provision_expense_2025_vnd") / config.anchor("f88_avg_principal_2025_vnd")

    rows, reaching = [], {}
    for share in shares:
        params = {"base": {**base, "gen_share_90_among_bad": share}}
        params["adverse"] = {**params["base"], **adverse}
        profiles = {k: strategy.recovery_profile(outcomes, v) for k, v in params.items()}
        rows += [row(parts, profiles, params, cutoffs, t, recommended)
                 for t in [actual] + config.anchor("scenario_bad_rate_levels")]
        money = realised(parts["holdout"], profiles["base"], params["base"])
        reaching[f"{share:g}"] = bad_rate_for_loss(parts["holdout"], money, f88)

    base_money = realised(parts["holdout"], strategy.recovery_profile(outcomes, base), base)
    model = portfolio(base_money, np.ones(len(base_money)), np.ones(len(base_money), dtype=bool))["annual_loss_rate"]
    return {"rows": rows, "share_90_levels": shares, "f88_annual_provision_rate": float(f88),
            "model_annual_loss_rate": model, "bad_rate_reaching_f88_loss": reaching}
