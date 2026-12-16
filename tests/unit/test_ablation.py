import numpy as np
import pytest

from f88cs.models import ablation
from f88cs.models.metrics import approval_at_bad_rate


def test_external_features_are_recognised():
    names = ["EXT_SOURCE_1", "app_ext_source_mean", "AMT_CREDIT", "bureau_debt_sum"]
    assert [n for n in names if not ablation.is_external(n)] == ["AMT_CREDIT", "bureau_debt_sum"]


def test_approval_at_bad_rate_takes_largest_passing_share():
    y = [0, 0, 1, 0, 0, 1]
    risk = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
    assert approval_at_bad_rate(y, risk, 0.0) == pytest.approx(2 / 6)
    assert approval_at_bad_rate(y, risk, 0.2) == pytest.approx(5 / 6)
    assert approval_at_bad_rate(y, risk, 0.5) == 1.0
    assert approval_at_bad_rate([1, 1], [0.1, 0.2], 0.1) == 0.0


def test_perfect_ranking_approves_every_good_customer():
    y = np.array([0] * 90 + [1] * 10)
    assert approval_at_bad_rate(y, y + np.linspace(0, 0.1, 100), 0.0) == pytest.approx(0.9)
    summary = ablation.holdout_summary(y, y + np.linspace(0, 0.1, 100), [0.05])
    assert summary["auc"] == 1.0 and set(summary["approval_at_bad_rate"]) == {"0.0500"}
