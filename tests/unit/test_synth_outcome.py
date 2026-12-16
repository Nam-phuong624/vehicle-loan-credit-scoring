import numpy as np
import pandas as pd
import pytest

from f88cs.synth.outcome import generate, recovery, validate


def toy_frame(n=20_000, seed=3):
    rng = np.random.default_rng(seed)
    car = rng.random(n) < 0.12
    value = np.where(car, rng.uniform(5e7, 4e8, n), rng.uniform(3e6, 4e7, n))
    return pd.DataFrame({
        "SK_ID_CURR": np.arange(n), "TARGET": (rng.random(n) < 0.08).astype(int),
        "ext_source": rng.random(n), "collateral_type": np.where(car, "car", "motorbike"),
        "market_value_vnd": value, "principal_vnd": value * rng.uniform(0.35, 0.7, n),
        "term_months": rng.integers(1, 37, n), "vehicle_age_years": rng.integers(0, 15, n),
    })


@pytest.fixture(scope="module")
def data():
    frame = toy_frame()
    return frame, generate.generate(frame)


def test_outcome_agrees_with_label(data):
    frame, out = data
    bad = frame["TARGET"] == 1
    assert ((out["max_dpd"] >= 30) == bad).all()
    assert ((out["reached_dpd90"] == 1) == (out["max_dpd"] >= 90)).all()


def test_loss_bounds_and_ratio(data):
    frame, out = data
    assert (out["recovery_vnd"] <= out["ead_vnd"]).all() and out["lgd"].between(0, 1).all()
    assert (out.loc[out["reached_dpd90"] == 0, ["recovery_vnd", "lgd"]] == 0).all().all()
    c = validate.checks(frame, out)
    assert c["share_90_among_bad"] == pytest.approx(0.35, abs=0.01)
    assert c["loss_ratio_car_over_motorbike"] == pytest.approx(c["loss_ratio_anchor"], rel=0.25)


def test_ead_within_first_third_of_term():
    principal = np.full(3000, 12e6)
    term = np.full(3000, 12.0)
    ead = generate.ead_at_default(principal, term, 1 / 3)
    assert set(np.round(ead / 1e6, 2)) == {12.0, 11.0, 10.0, 9.0}


def test_low_external_score_goes_severe_more_often():
    n = 20_000
    bad, car = np.ones(n, bool), np.zeros(n, bool)
    ext = np.random.default_rng(0).random(n)
    severe = generate.pick_severe(bad, car, ext, (0.3, 0.1), weight=0.7)
    assert severe.sum() == 6000
    assert ext[severe].mean() < ext[~severe].mean() - 0.05


def test_outcome_is_reproducible(data):
    frame, out = data
    pd.testing.assert_frame_equal(out, generate.generate(frame))


def lgd(value=10e6, ead=6e6, age=6, is_car=False, **changes):
    params = {**recovery.base_params(), **changes}
    return float(recovery.expected_lgd([ead], [value], [is_car], [age], params)[0])


def test_lgd_depends_on_collateral_time_and_cost():
    base = lgd()
    assert 0 < base < 1
    assert lgd(value=20e6) < base < lgd(value=7e6)
    assert lgd(age=14) > base > lgd(age=1)
    assert lgd(recovery_months_mean=9) > base
    assert lgd(recovery_cost_fixed_motorbike_vnd=2e6) > base
    assert lgd(liquidation_haircut=0.45) > base
    assert lgd(repossession_success_rate=0.0) == pytest.approx(1 - recovery.base_params()["recovery_unsecured_rate"])


def test_simulated_recovery_matches_expected_value():
    n = 200_000
    ead, value = np.full(n, 6e6), np.full(n, 10e6)
    car, age = np.zeros(n, bool), np.full(n, 8.0)
    got = recovery.simulate(ead, value, car, age, recovery.base_params(), np.random.default_rng(0))
    assert 1 - got.mean() / 6e6 == pytest.approx(lgd(age=8), abs=0.01)
