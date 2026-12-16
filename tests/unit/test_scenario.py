import numpy as np
import pandas as pd
import pytest

from f88cs.strategy import scenario


def test_weights_hit_the_target_bad_rate():
    bad = np.array([1] * 8 + [0] * 92)
    w = scenario.weights(bad, 0.30)
    assert (w * bad).sum() / w.sum() == pytest.approx(0.30)
    assert np.allclose(scenario.weights(bad, 0.08), 1.0)


def test_portfolio_is_rescaled_to_the_same_number_of_applications():
    money = pd.DataFrame({"balance_years_vnd": [10.0, 10.0], "expected_loss_vnd": [0.0, 5.0],
                          "expected_profit_vnd": [4.0, -6.0]})
    everyone = np.array([True, True])
    equal = scenario.portfolio(money, np.array([1.0, 1.0]), everyone)
    risky = scenario.portfolio(money, np.array([1.0, 3.0]), everyone)
    assert equal["profit_vnd"] == pytest.approx(-2.0) and equal["annual_loss_rate"] == pytest.approx(0.25)
    assert risky["profit_vnd"] == pytest.approx((4 - 18) * 2 / 4)
    assert risky["annual_loss_rate"] == pytest.approx(15 / 40)


def test_same_share_takes_lowest_risk_first():
    chosen = scenario.same_share_by(np.array([0.4, 0.1, 0.3, 0.2]), np.ones(4), 0.5)
    assert chosen.tolist() == [False, True, False, True]


def test_bad_rate_needed_for_a_loss_level():
    loans = pd.DataFrame({"bad": [1] * 10 + [0] * 90})
    money = pd.DataFrame({"balance_years_vnd": np.full(100, 1.0), "expected_loss_vnd": loans["bad"] * 0.4,
                          "expected_profit_vnd": np.zeros(100)})
    assert scenario.bad_rate_for_loss(loans, money, 0.10) == pytest.approx(0.25, abs=1e-3)
    assert scenario.bad_rate_for_loss(loans, money, 0.50) is None
