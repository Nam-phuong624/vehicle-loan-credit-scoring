import numpy as np
import pandas as pd
import pytest

from f88cs.strategy import cutoff


def toy_loans(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    p = rng.beta(1.2, 14, n)
    car = rng.random(n) < 0.12
    return pd.DataFrame({
        "pd": p, "score": 600 - 40 * np.log(p / (1 - p)), "bad": (rng.random(n) < p).astype(int),
        "collateral_type": np.where(car, "car", "motorbike"),
        "principal_vnd": np.where(car, 80e6, 7e6), "term_months": rng.integers(3, 25, n),
        "market_value_vnd": np.where(car, 160e6, 13e6), "vehicle_age_years": rng.integers(1, 12, n),
        "apr_effective": np.where(car, 0.9, 1.35),
    })


def toy_outcomes():
    return pd.DataFrame({
        "collateral_type": ["car"] * 4 + ["motorbike"] * 4, "reached_dpd30": 1,
        "reached_dpd90": [1, 0, 0, 0, 1, 1, 0, 0], "ead_vnd": 10e6, "market_value_vnd": 20e6,
        "vehicle_age_years": 6,
    })


def test_annuity_matches_published_example():
    interest, balance = cutoff.annuity_terms(np.array([10e6]), np.array([12.0]), np.array([1.3978]))
    assert 10e6 + interest[0] == pytest.approx(15.6e6, rel=0.01)
    assert 0 < balance[0] < 10e6


def test_recovery_profile_combines_roll_rate_and_lgd():
    params = cutoff.base_params()
    prof = cutoff.recovery_profile(toy_outcomes(), params)
    assert prof.loc["car", "lgd"] == pytest.approx(0.25 * prof.loc["car", "lgd_at_90"])
    assert prof.loc["motorbike", "lgd"] == pytest.approx(0.5 * prof.loc["motorbike", "lgd_at_90"])
    assert prof["lgd_at_90"].between(0, 1).all()


def test_table_is_monotone_and_recommendation_respects_appetite():
    loans = toy_loans()
    params = cutoff.base_params()
    money = cutoff.economics(loans, cutoff.recovery_profile(toy_outcomes(), params), params)
    table = cutoff.cutoff_table(loans, money, cutoff.cutoff_grid(loans["score"].to_numpy()))
    assert len(table) >= 10
    assert (np.diff(table["approval_rate"]) <= 0).all()
    assert table["bad_rate_approved"].iloc[0] > table["bad_rate_approved"].iloc[-1]
    chosen = cutoff.recommend(table, 0.05)
    assert table.loc[table.score_cutoff == chosen, "bad_rate_approved"].iloc[0] <= 0.05


def test_higher_pd_means_lower_profit():
    loans = toy_loans(200)
    params = cutoff.base_params()
    profile = cutoff.recovery_profile(toy_outcomes(), params)
    low = cutoff.economics(loans.assign(pd=0.02), profile, params)
    high = cutoff.economics(loans.assign(pd=0.40), profile, params)
    assert (low["expected_profit_vnd"] > high["expected_profit_vnd"]).all()
    assert (high["expected_loss_vnd"] > low["expected_loss_vnd"]).all()


def test_loss_multiplier_scales_loss_but_never_exceeds_exposure():
    loans = toy_loans(200).assign(pd=0.05)
    params = cutoff.base_params()
    profile = cutoff.recovery_profile(toy_outcomes(), params)
    base = cutoff.economics(loans, profile, params)
    doubled = cutoff.economics(loans, profile, {**params, "loss_multiplier": 2.0})
    extreme = cutoff.economics(loans, profile, {**params, "loss_multiplier": 1e6})
    assert np.allclose(doubled["expected_loss_vnd"], 2 * base["expected_loss_vnd"])
    assert (extreme["expected_loss_vnd"] <= loans["principal_vnd"] + 1e-6).all()


def test_collateral_effect_higher_ltv_means_higher_loss_given_default():
    loans = toy_loans(400).assign(collateral_type="motorbike", market_value_vnd=13e6, vehicle_age_years=6,
                                  term_months=12, pd=0.1)
    loans["ltv"] = np.where(np.arange(len(loans)) < 200, 0.40, 0.68)
    loans["principal_vnd"] = loans["ltv"] * loans["market_value_vnd"]
    params = cutoff.base_params()
    money = cutoff.economics(loans, cutoff.recovery_profile(toy_outcomes(), params), params)
    low, high = cutoff.collateral_effect(loans, money, params)
    assert (low["ltv_band"], high["ltv_band"]) == ("dưới 45%", "từ 65%")
    assert high["lgd_at_90"] > low["lgd_at_90"]
    assert high["annual_loss_rate"] > low["annual_loss_rate"]


def test_model_comparison_uses_same_volume_and_real_labels():
    loans = toy_loans(3000)
    rng = np.random.default_rng(1)
    loans["pd_scorecard"] = np.clip(loans["pd"] * np.exp(rng.normal(0, 1.0, len(loans))), 1e-4, 0.99)
    params = cutoff.base_params()
    result = cutoff.model_comparison(loans, cutoff.recovery_profile(toy_outcomes(), params), params, 700, [0.03, 0.05])
    vol = result["same_volume"]
    assert vol["lightgbm"]["n"] == vol["scorecard"]["n"]
    assert vol["only_lightgbm"]["n"] == vol["only_scorecard"]["n"]
    assert vol["only_lightgbm"]["bad_rate"] < vol["only_scorecard"]["bad_rate"]
    assert all(x["lightgbm"] >= x["scorecard"] for x in result["approval_at_bad_rate"])
