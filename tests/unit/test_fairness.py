import numpy as np
import pandas as pd
import pytest

from f88cs.monitoring import fairness


def test_group_stats_and_approval_ratio():
    frame = pd.DataFrame({
        "g": ["a"] * 4 + ["b"] * 4 + ["c"],
        "TARGET": [0, 0, 1, 1, 0, 0, 0, 1, 0],
        "pd_final": [0.05, 0.10, 0.30, 0.40, 0.05, 0.20, 0.25, 0.50, 0.1],
        "score_final": [620, 600, 500, 480, 620, 520, 510, 450, 600],
    })
    stats = fairness.group_stats(frame, "g", cutoff=550, min_n=2)
    assert set(stats) == {"a", "b"}
    assert stats["a"]["approval_rate"] == 0.5 and stats["b"]["approval_rate"] == 0.25
    assert stats["a"]["good_customers_rejected"] == 0
    assert stats["b"]["good_customers_rejected"] == pytest.approx(2 / 3)
    assert fairness.approval_ratio(stats) == 0.5


def test_age_band_edges():
    days = pd.Series(-np.array([25, 30.01, 44.9, 45.1]) * 365.25)
    assert fairness.age_band(days).tolist() == ["duoi_30", "30_44", "30_44", "tu_45"]
