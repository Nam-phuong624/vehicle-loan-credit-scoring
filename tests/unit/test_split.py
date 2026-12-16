import numpy as np
import pandas as pd
import pytest

from f88cs.models import split


@pytest.fixture(scope="module")
def labelled():
    rng = np.random.default_rng(0)
    return pd.DataFrame({"SK_ID_CURR": np.arange(20_000), "TARGET": (rng.random(20_000) < 0.08).astype(int)})


def test_shares_stratification_and_folds(labelled):
    s = split.make_splits(labelled, np.arange(30_000, 31_000), seed=42)
    assert s["SK_ID_CURR"].is_unique and len(s) == 21_000
    counts = s["split"].value_counts()
    assert counts["holdout"] == 4000 and counts["valid"] == 3000 and counts["train"] == 13_000
    summary = split.summarize(s, labelled, 42)
    rates = summary["target_rate"].values()
    assert max(rates) - min(rates) < 0.001
    assert sorted(s.loc[s.split == "train", "fold"].unique()) == [0, 1, 2, 3, 4]
    assert (s.loc[s.split != "train", "fold"] == -1).all()


def test_split_is_reproducible_and_order_free(labelled):
    a = split.make_splits(labelled, np.arange(5), seed=42)
    b = split.make_splits(labelled.sample(frac=1, random_state=1), np.arange(5), seed=42)
    pd.testing.assert_frame_equal(a, b)
    c = split.make_splits(labelled, np.arange(5), seed=7)
    assert not a["split"].equals(c["split"])
