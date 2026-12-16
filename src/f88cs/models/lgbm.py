"""LightGBM 5 fold, dừng sớm trên valid, ablation biến mô phỏng, SHAP.

Chạy: python -m f88cs.models.lgbm
"""
from __future__ import annotations

import time

import lightgbm as lgb
import numpy as np
import pandas as pd

from f88cs import config
from f88cs.io import write_json, write_parquet
from f88cs.models import data
from f88cs.models.metrics import auc, ks

PARAMS = {
    "objective": "binary", "metric": "auc", "learning_rate": 0.03, "num_leaves": 31, "min_child_samples": 150,
    "feature_fraction": 0.6, "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l1": 1.0, "lambda_l2": 5.0,
    "cat_smooth": 20, "min_data_per_group": 200, "verbosity": -1,
    # cố định số luồng để chạy lại ra cùng kết quả
    "num_threads": 8, "deterministic": True, "force_row_wise": True,
}
MAX_ROUNDS = 5000
EARLY_STOP = 200
SHAP_SAMPLE = 8000


def train_cv(frame: pd.DataFrame, features: list[str], seed: int, params: dict = PARAMS,
             max_rounds: int = MAX_ROUNDS, early_stop: int = EARLY_STOP):
    """Huấn luyện 1 mô hình mỗi fold.

    Dự báo: tập train dùng out-of-fold, các tập còn lại lấy trung bình các mô hình.
    """
    train, valid = data.part(frame, "train"), data.part(frame, "valid")
    x = frame[features]
    y = frame["TARGET"].to_numpy()
    fold = frame["fold"].to_numpy()
    preds = np.zeros(len(frame))
    models, fold_auc = [], []
    folds = sorted(np.unique(fold[train]))
    for k in folds:
        fit, held = train & (fold != k), train & (fold == k)
        dfit = lgb.Dataset(x[fit], label=y[fit], free_raw_data=True)
        dvalid = lgb.Dataset(x[valid], label=y[valid], reference=dfit)
        model = lgb.train({**params, "seed": seed + int(k)}, dfit, num_boost_round=max_rounds, valid_sets=[dvalid],
                          callbacks=[lgb.early_stopping(early_stop, verbose=False)])
        preds[held] = model.predict(x[held], num_iteration=model.best_iteration)
        preds[~train] += model.predict(x[~train], num_iteration=model.best_iteration) / len(folds)
        fold_auc.append(auc(y[held], preds[held]))
        models.append(model)
        print(f"fold {k}: {model.best_iteration} vòng, AUC {fold_auc[-1]:.4f}")
    return models, preds, fold_auc


def split_auc(frame: pd.DataFrame, preds: np.ndarray, split: str) -> float:
    m = data.part(frame, split)
    return auc(frame.loc[m, "TARGET"], preds[m])


def shap_importance(models: list, x: pd.DataFrame) -> pd.DataFrame:
    """Trung bình |SHAP| (TreeSHAP của LightGBM) qua các mô hình fold."""
    total = np.zeros(x.shape[1])
    for model in models:
        contrib = model.predict(x, num_iteration=model.best_iteration, pred_contrib=True)
        total += np.abs(contrib[:, :-1]).mean(axis=0)
    out = pd.DataFrame({"feature": x.columns, "mean_abs_shap": total / len(models)})
    return out.sort_values("mean_abs_shap", ascending=False).reset_index(drop=True)


def main() -> None:
    seed = config.seed()
    real = data.feature_names()
    everything = data.feature_names(include_syn=True)
    frame = data.load_frame(everything)

    start = time.time()
    print(f"REAL: {len(real)} biến")
    models, preds, fold_auc = train_cv(frame, real, seed)
    print(f"REAL+SYN: {len(everything)} biến")
    _, preds_syn, _ = train_cv(frame, everything, seed)

    write_parquet(pd.DataFrame({"SK_ID_CURR": frame["SK_ID_CURR"], "split": frame["split"], "pd": preds}),
                  config.PROC_DIR / "scores_lgbm.parquet")
    model_dir = config.MODELS_DIR / "lgbm"
    model_dir.mkdir(parents=True, exist_ok=True)
    for k, model in enumerate(models):
        model.save_model(model_dir / f"fold{k}.txt", num_iteration=model.best_iteration)

    hold = frame.index[data.part(frame, "holdout")]
    sample = frame.loc[hold, real].sample(n=min(SHAP_SAMPLE, len(hold)), random_state=seed)
    shap_importance(models, sample).head(20).to_csv(config.REPORTS_DIR / "shap_top20.csv", index=False)

    real_only = split_auc(frame, preds, "holdout")
    with_syn = split_auc(frame, preds_syn, "holdout")
    m = data.part(frame, "holdout")
    result = {
        "auc_holdout": real_only, "gini_holdout": 2 * real_only - 1,
        "ks_holdout": ks(frame.loc[m, "TARGET"], preds[m]), "auc_valid": split_auc(frame, preds, "valid"),
        "cv_auc_mean": float(np.mean(fold_auc)), "cv_auc_std": float(np.std(fold_auc, ddof=1)),
        "cv_auc_folds": fold_auc, "auc_holdout_real_only": real_only, "auc_holdout_real_plus_syn": with_syn,
        "auc_delta_syn": with_syn - real_only, "n_features_real": len(real),
        "n_features_real_plus_syn": len(everything), "best_iterations": [mdl.best_iteration for mdl in models],
    }
    write_json(config.METRICS_DIR / "lgbm.json", result)
    print(result)
    print(f"{(time.time() - start) / 60:.1f} phút")


if __name__ == "__main__":
    main()
