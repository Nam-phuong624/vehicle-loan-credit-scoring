import numpy as np
import pandas as pd
import pytest

from f88cs.models import data, lgbm

PARAMS = {**lgbm.PARAMS, "min_child_samples": 20, "num_threads": 2, "min_data_per_group": 20}


@pytest.fixture(scope="module")
def toy():
    rng = np.random.default_rng(0)
    n = 6000
    x1, x2 = rng.normal(size=n), rng.normal(size=n)
    y = (rng.random(n) < 1 / (1 + np.exp(-(-2 + 1.5 * x1)))).astype(float)
    split = np.array(["train"] * 4000 + ["valid"] * 1000 + ["holdout"] * 1000)
    fold = np.where(split == "train", np.arange(n) % 5, -1)
    return pd.DataFrame({"x1": x1, "noise": x2, "split": split, "fold": fold, "TARGET": y})


@pytest.fixture(scope="module")
def fitted(toy):
    return lgbm.train_cv(toy, ["x1", "noise"], seed=42, params=PARAMS, max_rounds=200, early_stop=20)


def test_five_models_and_signal(toy, fitted):
    models, preds, fold_auc = fitted
    assert len(models) == 5 and len(fold_auc) == 5
    assert lgbm.split_auc(toy, preds, "holdout") > 0.75
    assert ((preds > 0) & (preds < 1)).all()


def test_train_predictions_are_out_of_fold(toy, fitted):
    models, preds, _ = fitted
    held = data.part(toy, "train") & (toy["fold"] == 2).to_numpy()
    expected = models[2].predict(toy.loc[held, ["x1", "noise"]], num_iteration=models[2].best_iteration)
    assert np.allclose(preds[held], expected)


def test_reproducible(toy, fitted):
    again = lgbm.train_cv(toy, ["x1", "noise"], seed=42, params=PARAMS, max_rounds=200, early_stop=20)[1]
    assert np.allclose(fitted[1], again)


def test_shap_ranks_real_signal_first(toy, fitted):
    imp = lgbm.shap_importance(fitted[0], toy[["x1", "noise"]].head(500))
    assert list(imp["feature"]) == ["x1", "noise"] and imp["mean_abs_shap"].iloc[0] > 0


def test_models_exclude_sensitive_and_simulated_by_default():
    real = data.feature_names()
    assert "CODE_GENDER" not in real and not [f for f in real if f.startswith("syn_")]
    assert any(f.startswith("syn_") for f in data.feature_names(include_syn=True))
