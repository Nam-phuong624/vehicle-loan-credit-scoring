from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from f88cs import config
from f88cs.synth.application import collateral, customer, generate, loan, validate


def toy_app(n=4000, seed=1):
    rng = np.random.default_rng(seed)
    owns = rng.random(n) < 0.34
    income = np.round(rng.lognormal(11.9, 0.5, n), -2)
    annuity = rng.uniform(5_000, 40_000, n)
    annuity[:5] = np.nan
    return pd.DataFrame({
        "SK_ID_CURR": np.arange(100_000, 100_000 + n),
        "AMT_INCOME_TOTAL": income,
        "AMT_CREDIT": np.round(income * rng.uniform(0.5, 8, n), -2),
        "AMT_ANNUITY": annuity,
        "REGION_RATING_CLIENT": rng.choice([1, 2, 3], n, p=[0.1, 0.75, 0.15]),
        "REGION_POPULATION_RELATIVE": rng.uniform(0.001, 0.07, n),
        "FLAG_OWN_CAR": np.where(owns, "Y", "N"),
        "OWN_CAR_AGE": np.where(owns, rng.integers(0, 40, n), np.nan),
    })


@pytest.fixture(scope="module")
def app():
    return toy_app()


@pytest.fixture(scope="module")
def frames(app):
    return generate.generate(app)


def test_income_mapping_keeps_rank_and_mean():
    x = pd.Series(np.random.default_rng(0).lognormal(10, 1, 20_000))
    out = customer.income_vnd(x, mean=10e6, p90_over_p10=5.6)
    assert validate.spearman(out, x) > 0.999
    assert out.mean() == pytest.approx(10e6, rel=0.02)
    assert np.quantile(out, 0.9) / np.quantile(out, 0.1) == pytest.approx(5.6, rel=0.02)


def test_region_margins_and_direction():
    rating = np.repeat([1, 2, 3], [1000, 7000, 2000])
    shares = {"A": 0.2, "B": 0.5, "C": 0.3}
    income = {"A": 8e6, "B": 6e6, "C": 4e6}
    region = customer.assign_regions(rating, shares, income, affinity=1.5)
    got = pd.Series(region).value_counts(normalize=True)
    for r, s in shares.items():
        assert got[r] == pytest.approx(s, abs=0.005)
    rich = pd.Series(region == "A").groupby(rating).mean()
    assert rich[1] > rich[2] > rich[3]


def test_urban_share_within_each_region():
    region = np.array(["A"] * 1000 + ["B"] * 500)
    density = np.random.default_rng(0).random(1500)
    flag = customer.urban_flag(region, density, 0.38)
    assert flag[:1000].sum() == 380 and flag[1000:].sum() == 190
    assert density[:1000][flag[:1000] == 1].min() > density[:1000][flag[:1000] == 0].max()


def test_car_only_for_owners_and_keeps_real_age(app, frames):
    col = frames["syn_collateral"]
    car = col["collateral_type"] == "car"
    assert car.any() and (app.loc[car, "FLAG_OWN_CAR"] == "Y").all()
    known = car & app["OWN_CAR_AGE"].notna()
    assert np.allclose(col.loc[known, "vehicle_age_years"], app.loc[known, "OWN_CAR_AGE"])
    cap = config.anchor("gen_motorbike_age_cap")
    assert col.loc[~car, "vehicle_age_years"].between(0, cap).all()


def test_loan_respects_limits(frames):
    col, ln = frames["syn_collateral"], frames["syn_loan"]
    assert (ln["principal_vnd"] > 0).all()
    assert (ln["principal_vnd"] <= config.anchor("f88_max_ltv") * col["market_value_vnd"] + 1).all()
    assert (ln["principal_vnd"] <= config.anchor("f88_max_loan_vnd")).all()
    assert ln["term_months"].between(1, 36).all() and ln["term_months"].notna().all()
    assert np.allclose(ln["ltv"], ln["principal_vnd"] / col["market_value_vnd"])


def test_ltv_follows_debt_burden(app, frames):
    burden = app["AMT_CREDIT"] / app["AMT_INCOME_TOTAL"]
    assert validate.spearman(frames["syn_loan"]["ltv"], burden) > 0.9
    assert loan.ltv_floor_factor(0.528, 0.70) == pytest.approx(0.5086, abs=1e-4)


def test_segment_noise_stays_adjacent():
    kind = np.array(["motorbike"] * 10_000)
    income = np.arange(10_000, dtype=float)
    clean = collateral.vehicle_segment(kind, income, [0.55, 0.9], [0.35, 0.75], 0.0)
    noisy = collateral.vehicle_segment(kind, income, [0.55, 0.9], [0.35, 0.75], 0.15)
    order = {"economy": 0, "mid": 1, "premium": 2}
    diff = np.abs(pd.Series(noisy).map(order) - pd.Series(clean).map(order))
    assert diff.max() == 1 and diff.mean() == pytest.approx(0.15, abs=0.01)


def test_same_seed_same_output(app, frames):
    again = generate.generate(app)
    for name, df in frames.items():
        pd.testing.assert_frame_equal(df, again[name])


def test_application_layer_never_mentions_the_label():
    folder = Path(generate.__file__).parent
    for f in folder.glob("*.py"):
        assert ("TAR" + "GET") not in f.read_text(encoding="utf-8"), f.name
