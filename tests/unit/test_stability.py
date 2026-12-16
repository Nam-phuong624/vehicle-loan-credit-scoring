import numpy as np
import pandas as pd
import pytest

from f88cs.monitoring import stability


def test_identical_distributions_give_zero():
    x = np.random.default_rng(0).normal(size=10_000)
    assert stability.psi_numeric(x, x) == pytest.approx(0, abs=1e-12)


def test_shift_is_detected():
    rng = np.random.default_rng(0)
    base = rng.normal(size=50_000)
    assert stability.psi_numeric(base, rng.normal(size=50_000)) < 0.01
    assert stability.psi_numeric(base, rng.normal(0.6, 1, 50_000)) > 0.25


def test_missing_values_form_their_own_bin():
    base = np.arange(1000, dtype=float)
    shifted = base.copy()
    shifted[:400] = np.nan
    assert stability.psi_numeric(base, shifted) > 0.25


def test_categorical_and_status():
    a = pd.Series(["x"] * 50 + ["y"] * 50)
    b = pd.Series(["x"] * 90 + ["y"] * 10)
    assert stability.psi_categorical(a, a) == pytest.approx(0, abs=1e-12)
    assert stability.psi_categorical(a, b) > 0.25
    assert [stability.status(v) for v in (0.05, 0.15, 0.3)] == ["ổn định", "theo dõi", "cảnh báo"]
