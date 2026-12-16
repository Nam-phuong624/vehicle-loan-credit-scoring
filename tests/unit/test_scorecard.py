import numpy as np
import pandas as pd
import pytest

from f88cs.models import scorecard


@pytest.fixture(scope="module")
def sample():
    rng = np.random.default_rng(0)
    x = rng.normal(size=20_000)
    y = (rng.random(20_000) < 1 / (1 + np.exp(-(-2.5 + x)))).astype(int)
    s = pd.Series(x, name="x")
    s[:500] = np.nan
    return s, y


def test_binning_is_monotonic_and_keeps_missing(sample):
    x, y = sample
    binning = scorecard.fit_binning(x, y)
    table = scorecard.bin_table(binning).drop(index="Totals")
    numeric = table[~table["Bin"].astype(str).isin(["Special", "Missing"])]
    assert np.all(np.diff(numeric["WoE"].astype(float)) < 0), "rủi ro tăng theo x nên WoE phải giảm"
    assert int(table.loc[table["Bin"].astype(str) == "Missing", "Count"].iloc[0]) == 500
    assert scorecard.information_value(binning) > 0.3


def test_scaling_anchor_points():
    factor, offset = scorecard.scaling()
    assert offset + factor * np.log(50) == pytest.approx(600)
    assert offset + factor * np.log(100) == pytest.approx(620)


def test_points_sum_to_score():
    woe = np.array([[0.5, -0.2], [-1.0, 0.3]])
    coef, intercept = np.array([-0.8, -0.5]), -2.4
    total = sum(scorecard.points(woe[:, j], coef[j], intercept, 2) for j in range(2))
    factor, offset = scorecard.scaling()
    log_odds_bad = intercept + woe @ coef
    assert np.allclose(total, offset - factor * log_odds_bad)


def test_screen_drops_duplicates_and_weak():
    rng = np.random.default_rng(1)
    a, b = rng.normal(size=5000), rng.normal(size=5000)
    woe = pd.DataFrame({"a": a, "a_copy": a + rng.normal(0, 0.05, 5000), "b": b, "weak": rng.normal(size=5000)})
    iv = {"a": 0.4, "a_copy": 0.39, "b": 0.2, "weak": 0.001}
    assert scorecard.screen(woe, iv) == ["a", "b"]


def test_logit_removes_wrong_sign():
    rng = np.random.default_rng(2)
    good = rng.normal(size=20_000)
    noise = good * 0.6 + rng.normal(size=20_000)
    y = (rng.random(20_000) < 1 / (1 + np.exp(-(-2.5 - good + 0.5 * noise)))).astype(int)
    names, coef, _ = scorecard.fit_logit(pd.DataFrame({"good": good, "flip": noise}), y, ["good", "flip"])
    assert names == ["good"] and (coef < 0).all()
