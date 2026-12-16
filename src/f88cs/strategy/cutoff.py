"""Chiến lược ngưỡng duyệt: tỷ lệ duyệt, nợ xấu, tổn thất kỳ vọng và lợi nhuận theo ngưỡng điểm.

Chạy: python -m f88cs.strategy.cutoff
Ngưỡng được chọn trên valid; số báo cáo tính trên holdout.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from f88cs import config
from f88cs.io import write_json
from f88cs.models import data
from f88cs.models.metrics import approval_at_bad_rate
from f88cs.strategy import memo
from f88cs.synth.outcome import recovery

# tham số có khoảng low/high được chạy độ nhạy
SENSITIVE = [
    "f88_effective_rate_example", "strategy_interest_realisation", "strategy_funding_cost_annual",
    "strategy_opex_annual_ratio", "strategy_origination_cost_vnd", "repossession_success_rate",
    "liquidation_haircut", "motorbike_depreciation_annual", "car_depreciation_annual", "recovery_months_mean",
    "recovery_cost_ratio", "recovery_cost_fixed_motorbike_vnd", "recovery_cost_fixed_car_vnd", "recovery_unsecured_rate",
    "gen_share_90_among_bad", "strategy_max_bad_rate",
]
# hướng làm kết quả xấu đi, dùng cho kịch bản bất lợi đồng thời
ADVERSE = {
    "f88_effective_rate_example": "low", "strategy_interest_realisation": "low", "strategy_funding_cost_annual": "high",
    "strategy_opex_annual_ratio": "high", "strategy_origination_cost_vnd": "high", "repossession_success_rate": "low",
    "liquidation_haircut": "high", "motorbike_depreciation_annual": "high", "car_depreciation_annual": "high",
    "recovery_months_mean": "high", "recovery_cost_ratio": "high", "recovery_cost_fixed_motorbike_vnd": "high",
    "recovery_cost_fixed_car_vnd": "high", "recovery_unsecured_rate": "low", "gen_share_90_among_bad": "high",
}
QUANTILES = [0.0, 0.02, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70,
             0.75, 0.80, 0.85, 0.90, 0.95]


def base_params() -> dict:
    ids = dict.fromkeys(SENSITIVE + recovery.PARAM_IDS + ["gen_default_window_share"])
    return {i: config.anchor(i) for i in ids}


def annuity_terms(principal: np.ndarray, term: np.ndarray, apr: np.ndarray):
    """(tổng lãi phí theo hợp đồng, dư nợ bình quân) của khoản trả góp đều; apr là lãi suất hiệu dụng năm."""
    monthly = (1 + apr) ** (1 / 12) - 1
    payment = principal * monthly / (1 - (1 + monthly) ** (-term))
    interest = payment * term - principal
    return interest, interest / (monthly * term)


def recovery_profile(outcomes: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Theo loại xe, trong các khoản xấu: xác suất lên 90+, LGD khi đã 90+, LGD gộp (khớp định nghĩa PD 30+).

    outcomes: collateral_type, reached_dpd30, reached_dpd90, ead_vnd, market_value_vnd, vehicle_age_years.
    """
    base_share = config.anchor("gen_share_90_among_bad")
    bad = outcomes[outcomes["reached_dpd30"] == 1]
    rows = {}
    for kind, group in bad.groupby("collateral_type"):
        severe = group[group["reached_dpd90"] == 1]
        p90 = group["reached_dpd90"].mean() * params["gen_share_90_among_bad"] / base_share
        lgd90 = loan_lgd(severe, severe["ead_vnd"].to_numpy(), params).mean()
        rows[kind] = {"p_90_given_bad": float(p90), "lgd_at_90": float(lgd90), "lgd": float(p90 * lgd90)}
    return pd.DataFrame(rows).T


def loan_lgd(loans: pd.DataFrame, ead: np.ndarray, params: dict) -> np.ndarray:
    """LGD kỳ vọng khi đã 90+ của từng khoản, theo giá, loại và tuổi xe của chính khoản đó."""
    return recovery.expected_lgd(ead, loans["market_value_vnd"].to_numpy(float),
                                 (loans["collateral_type"] == "car").to_numpy(),
                                 loans["vehicle_age_years"].to_numpy(float), params)


def economics(loans: pd.DataFrame, profile: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Doanh thu, tổn thất, chi phí kỳ vọng từng khoản.

    loans: pd, principal_vnd, term_months, apr_effective, collateral_type, market_value_vnd, vehicle_age_years.
    """
    p = loans["pd"].to_numpy()
    principal = loans["principal_vnd"].to_numpy(float)
    term = loans["term_months"].to_numpy(float)
    apr = loans["apr_effective"].to_numpy(float) * (
        params["f88_effective_rate_example"] / config.anchor("f88_effective_rate_example"))
    window = params["gen_default_window_share"]
    interest, balance = annuity_terms(principal, term, apr)
    # khoản vỡ nợ chỉ trả lãi tới lúc vỡ, trung bình giữa cửa sổ vỡ nợ
    collected = params["strategy_interest_realisation"] * interest * ((1 - p) + p * window / 2)
    ead = principal * (1 - (np.maximum(np.ceil(term * window), 1) - 1) / (2 * term))
    # xác suất lên 90+ theo loại xe; LGD khi đã 90+ theo từng khoản
    lgd = profile.loc[loans["collateral_type"], "p_90_given_bad"].to_numpy() * loan_lgd(loans, ead, params)
    balance_years = balance * term / 12
    # loss_multiplier chỉ khác 1 trong kịch bản ép tổn thất; một khoản không thể mất quá dư nợ lúc vỡ
    loss = np.minimum(params.get("loss_multiplier", 1.0) * p * lgd, 1.0) * ead
    out = pd.DataFrame({
        "expected_revenue_vnd": collected,
        "expected_loss_vnd": loss,
        "funding_cost_vnd": params["strategy_funding_cost_annual"] * balance_years,
        "opex_vnd": params["strategy_opex_annual_ratio"] * balance_years + params["strategy_origination_cost_vnd"],
        "balance_years_vnd": balance_years,
    }, index=loans.index)
    out["expected_profit_vnd"] = (out["expected_revenue_vnd"] - out["expected_loss_vnd"]
                                  - out["funding_cost_vnd"] - out["opex_vnd"])
    return out


def cutoff_grid(scores: np.ndarray) -> list[int]:
    """Ngưỡng điểm nguyên lấy theo phân vị điểm."""
    return sorted({int(np.floor(np.quantile(scores, q))) for q in QUANTILES})


def cutoff_table(loans: pd.DataFrame, money: pd.DataFrame, cutoffs: list[int]) -> pd.DataFrame:
    """loans: score, bad (nhãn thật), pd, collateral_type; money: kết quả economics cùng chỉ số."""
    rows = []
    for c in cutoffs:
        approved = loans["score"] >= c
        if not approved.any():
            continue
        totals = money[approved].sum()
        rows.append({
            "score_cutoff": c, "approval_rate": float(approved.mean()),
            "bad_rate_approved": float(loans.loc[approved, "bad"].mean()),
            **{k: float(totals[k]) for k in ("expected_loss_vnd", "expected_revenue_vnd", "expected_profit_vnd",
                                              "funding_cost_vnd", "opex_vnd")},
            "n_approved": int(approved.sum()), "mean_pd_approved": float(loans.loc[approved, "pd"].mean()),
            "car_share_approved": float((loans.loc[approved, "collateral_type"] == "car").mean()),
        })
    return pd.DataFrame(rows)


def recommend(table: pd.DataFrame, max_bad_rate: float) -> int:
    """Lợi nhuận kỳ vọng cao nhất trong các ngưỡng giữ được nợ xấu dưới khẩu vị rủi ro."""
    ok = table[table["bad_rate_approved"] <= max_bad_rate]
    if ok.empty:
        return int(table.loc[table["bad_rate_approved"].idxmin(), "score_cutoff"])
    return int(ok.loc[ok["expected_profit_vnd"].idxmax(), "score_cutoff"])


def evaluate(parts: dict[str, pd.DataFrame], outcomes: pd.DataFrame, cutoffs: list[int], params: dict):
    """Bảng ngưỡng cho valid và holdout cùng ngưỡng đề xuất (chọn trên valid)."""
    profile = recovery_profile(outcomes, params)
    tables = {name: cutoff_table(loans, economics(loans, profile, params), cutoffs) for name, loans in parts.items()}
    return tables, recommend(tables["valid"], params["strategy_max_bad_rate"]), profile


def summary_row(table: pd.DataFrame, cutoff: int) -> dict:
    row = table[table["score_cutoff"] == cutoff].iloc[0]
    return {"cutoff": int(cutoff), "approval_rate": float(row["approval_rate"]),
            "bad_rate": float(row["bad_rate_approved"]), "profit_vnd": float(row["expected_profit_vnd"])}


def loss_gap(loans: pd.DataFrame, outcomes: pd.DataFrame, params: dict) -> dict:
    """Tổn thất mô phỏng mỗi năm trên dư nợ (duyệt tất cả) so với chi phí dự phòng F88 công bố."""
    money = economics(loans, recovery_profile(outcomes, params), params)
    model = float(money["expected_loss_vnd"].sum() / money["balance_years_vnd"].sum())
    f88 = config.anchor("f88_provision_expense_2025_vnd") / config.anchor("f88_avg_principal_2025_vnd")
    return {"model_annual_loss_rate": model, "f88_annual_provision_rate": float(f88), "loss_multiplier": float(f88 / model)}


def sensitivity(parts, outcomes, cutoffs, base: dict, base_cutoff: int) -> dict:
    def run(changes: dict) -> dict:
        tables, cutoff, _ = evaluate(parts, outcomes, cutoffs, {**base, **changes})
        row = summary_row(tables["holdout"], cutoff)
        row["profit_at_base_cutoff_vnd"] = summary_row(tables["holdout"], base_cutoff)["profit_vnd"]
        return row

    out = {}
    for name in SENSITIVE:
        a = config.anchors()[name]
        out[name] = {side: {"value": a[side], **run({name: a[side]})} for side in ("low", "high")}
    out["all_adverse"] = run({n: config.anchors()[n][side] for n, side in ADVERSE.items()})
    gap = loss_gap(parts["holdout"], outcomes, base)
    out["loss_at_f88_provision_level"] = {**gap, **run({"loss_multiplier": gap["loss_multiplier"]})}
    return out


def load_parts() -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Hồ sơ valid/holdout kèm khoản vay mô phỏng; kết cục tập train để ước lượng thu hồi."""
    scores = pd.read_parquet(config.PROC_DIR / "pd_final.parquet")
    loan = pd.read_parquet(config.SYN_DIR / "syn_loan.parquet")
    col = pd.read_parquet(config.SYN_DIR / "syn_collateral.parquet",
                          columns=["SK_ID_CURR", "collateral_type", "market_value_vnd", "vehicle_age_years"])
    outcome = pd.read_parquet(config.SYN_DIR / "syn_outcome.parquet")
    frame = data.load_frame([])[["SK_ID_CURR", "TARGET"]]
    scorecard = pd.read_parquet(config.PROC_DIR / "scores_scorecard.parquet", columns=["SK_ID_CURR", "pd"])
    frame = frame.merge(scorecard.rename(columns={"pd": "pd_scorecard"}), on="SK_ID_CURR")
    merged = (scores.merge(frame, on="SK_ID_CURR").merge(loan, on="SK_ID_CURR").merge(col, on="SK_ID_CURR")
              .rename(columns={"pd_final": "pd", "score_final": "score", "TARGET": "bad"}))
    parts = {s: merged[merged["split"] == s].reset_index(drop=True) for s in ("valid", "holdout")}
    train_ids = scores.loc[scores["split"] == "train", "SK_ID_CURR"]
    outcomes = outcome[outcome["SK_ID_CURR"].isin(train_ids)].merge(col, on="SK_ID_CURR")
    return parts, outcomes


def segment_summary(loans: pd.DataFrame, money: pd.DataFrame, cutoff: int) -> dict:
    """Kết quả ở ngưỡng đề xuất theo loại tài sản."""
    out = {}
    for kind in ("motorbike", "car"):
        mask = loans["collateral_type"] == kind
        approved = mask & (loans["score"] >= cutoff)
        principal = loans.loc[approved, "principal_vnd"].sum()
        out[kind] = {
            "approval_rate": float(approved.sum() / mask.sum()),
            "bad_rate": float(loans.loc[approved, "bad"].mean()),
            "principal_vnd": float(principal),
            "loss_over_principal": float(money.loc[approved, "expected_loss_vnd"].sum() / principal),
            "profit_over_principal": float(money.loc[approved, "expected_profit_vnd"].sum() / principal),
        }
    return out


LTV_EDGES = [0.0, 0.45, 0.55, 0.65, 1.01]
LTV_LABELS = ["dưới 45%", "45-55%", "55-65%", "từ 65%"]


def collateral_effect(loans: pd.DataFrame, money: pd.DataFrame, params: dict) -> list[dict]:
    """Theo loại xe và dải LTV (duyệt tất cả): PD, kỳ hạn, LGD khi 90+, tổn thất và lợi nhuận mỗi năm trên dư nợ.

    Tính theo năm vì kỳ hạn tăng theo LTV: tổng cả đời khoản vay sẽ làm LTV cao trông lãi hơn chỉ do vay lâu hơn.
    """
    principal = loans["principal_vnd"].to_numpy(float)
    term = loans["term_months"].to_numpy(float)
    ead = principal * (1 - (np.maximum(np.ceil(term * params["gen_default_window_share"]), 1) - 1) / (2 * term))
    lgd = loan_lgd(loans, ead, params)
    band = pd.cut(loans["ltv"], LTV_EDGES, labels=LTV_LABELS, right=False)
    rows = []
    for kind in ("motorbike", "car"):
        for label in LTV_LABELS:
            mask = ((loans["collateral_type"] == kind) & (band == label)).to_numpy()
            if not mask.any():
                continue
            balance = money.loc[mask, "balance_years_vnd"].sum()
            rows.append({
                "collateral_type": kind, "ltv_band": label, "n": int(mask.sum()),
                "mean_pd": float(loans.loc[mask, "pd"].mean()), "mean_term_months": float(term[mask].mean()),
                "lgd_at_90": float(lgd[mask].mean()),
                "annual_loss_rate": float(money.loc[mask, "expected_loss_vnd"].sum() / balance),
                "annual_return": float(money.loc[mask, "expected_profit_vnd"].sum() / balance),
            })
    return rows


def model_comparison(loans: pd.DataFrame, profile: pd.DataFrame, params: dict, cutoff: int,
                     targets: list[float]) -> dict:
    """LightGBM (cột pd, score) so với scorecard (cột pd_scorecard), chấm bằng nhãn thật.

    Đổi chỗ: scorecard nhận đúng bằng số hồ sơ LightGBM nhận ở ngưỡng đề xuất, rồi so hai phần khác nhau.
    Lợi nhuận tính với kết cục thật của từng hồ sơ (PD thay bằng nhãn 0/1) nên không dựa vào dự báo của mô hình nào.
    """
    bad = loans["bad"].to_numpy(float)
    risk = {"lightgbm": loans["pd"].to_numpy(float), "scorecard": loans["pd_scorecard"].to_numpy(float)}
    approved = (loans["score"] >= cutoff).to_numpy()
    n = int(approved.sum())
    other = np.zeros(len(loans), dtype=bool)
    other[np.argsort(risk["scorecard"], kind="stable")[:n]] = True
    realised = economics(loans.assign(pd=bad), profile, params)["expected_profit_vnd"].to_numpy()

    def block(mask: np.ndarray) -> dict:
        return {"n": int(mask.sum()), "bad_rate": float(bad[mask].mean()) if mask.any() else 0.0,
                "realised_profit_vnd": float(realised[mask].sum())}

    return {
        "approval_at_bad_rate": [
            {"bad_rate": float(t), **{name: approval_at_bad_rate(bad, r, t) for name, r in risk.items()}} for t in targets],
        "same_volume": {"lightgbm": block(approved), "scorecard": block(other),
                        "only_lightgbm": block(approved & ~other), "only_scorecard": block(other & ~approved)},
    }


def main() -> None:
    parts, outcomes = load_parts()
    params = base_params()
    cutoffs = cutoff_grid(parts["valid"]["score"].to_numpy())
    tables, cutoff, profile = evaluate(parts, outcomes, cutoffs, params)
    hold = tables["holdout"]
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    hold.to_csv(config.TABLES_DIR / "cutoff_table.csv", index=False)

    money = economics(parts["holdout"], profile, params)
    profit_max = int(hold.loc[hold["expected_profit_vnd"].idxmax(), "score_cutoff"])
    row = summary_row(hold, cutoff)
    result = {
        "recommended_cutoff": cutoff, "approval_rate": row["approval_rate"], "bad_rate": row["bad_rate"],
        "profit_vnd": row["profit_vnd"], "max_bad_rate": params["strategy_max_bad_rate"],
        "profit_max_unconstrained": summary_row(hold, profit_max),
        "approve_all": summary_row(hold, int(hold["score_cutoff"].min())),
        "recovery_profile": profile.round(4).to_dict("index"),
        "segments": segment_summary(parts["holdout"], money, cutoff),
        "collateral_effect": collateral_effect(parts["holdout"], money, params),
        "model_comparison": model_comparison(parts["holdout"], profile, params, cutoff,
                                             sorted([0.03, row["bad_rate"], 0.06])),
        "assumptions": SENSITIVE + ["gen_default_window_share", "f88_max_ltv", "p_car_collateral_given_owner",
                                    "f88_provision_expense_2025_vnd", "f88_avg_principal_2025_vnd"],
        "sensitivity": sensitivity(parts, outcomes, cutoffs, params, cutoff),
    }
    write_json(config.METRICS_DIR / "strategy.json", result)
    (config.DOCS_DIR / "strategy_memo.md").write_text(memo.render(result, hold), encoding="utf-8")
    print(hold[["score_cutoff", "approval_rate", "bad_rate_approved", "expected_profit_vnd"]].to_string(index=False))
    print({k: result[k] for k in ("recommended_cutoff", "approval_rate", "bad_rate", "profit_vnd", "segments")})


if __name__ == "__main__":
    main()
