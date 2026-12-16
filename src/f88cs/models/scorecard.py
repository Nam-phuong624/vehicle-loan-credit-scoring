"""Scorecard: binning đơn điệu, WoE/IV, chọn biến, hồi quy logistic, quy đổi điểm.

Chạy: python -m f88cs.models.scorecard
Mọi bước fit và chọn biến chỉ dùng tập train.
"""
from __future__ import annotations

import pickle
import warnings

import numpy as np
import pandas as pd
from optbinning import OptimalBinning
from sklearn.linear_model import LogisticRegression

from f88cs import config
from f88cs.io import write_json, write_parquet
from f88cs.models import data
from f88cs.models.metrics import auc, ks

PDO, BASE_SCORE, BASE_ODDS = 20, 600, 50
MIN_IV = 0.02
MAX_CORR = 0.70
MAX_VIF = 5.0
MAX_CANDIDATES = 45
MAX_FEATURES = 25


def fit_binning(x: pd.Series, y: np.ndarray) -> OptimalBinning:
    """Binning tối ưu; biến số buộc WoE đơn điệu, giá trị thiếu thành một nhóm riêng."""
    numeric = x.dtype.kind in "fiu"
    opts = dict(name=str(x.name), max_n_prebins=20, min_prebin_size=0.05, max_n_bins=6, time_limit=20)
    if numeric:
        binning = OptimalBinning(dtype="numerical", monotonic_trend="auto_asc_desc", **opts)
        values = x.to_numpy(dtype=float)
    else:
        binning = OptimalBinning(dtype="categorical", cat_cutoff=0.01, **opts)
        values = x.astype(object).to_numpy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        binning.fit(values, y)
    return binning


def bin_table(binning: OptimalBinning) -> pd.DataFrame:
    return binning.binning_table.build(add_totals=True)


def information_value(binning: OptimalBinning) -> float:
    return float(bin_table(binning).loc["Totals", "IV"])


def transform_woe(binning: OptimalBinning, x: pd.Series) -> np.ndarray:
    values = x.to_numpy(dtype=float) if x.dtype.kind in "fiu" else x.astype(object).to_numpy()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return binning.transform(values, metric="woe", metric_missing="empirical", metric_special="empirical")


def max_vif(x: np.ndarray) -> float:
    """VIF lớn nhất, lấy từ đường chéo nghịch đảo ma trận tương quan."""
    if x.shape[1] < 2:
        return 1.0
    corr = np.corrcoef(x, rowvar=False)
    return float(np.max(np.diag(np.linalg.pinv(corr))))


def screen(woe: pd.DataFrame, iv: dict[str, float], min_iv: float = MIN_IV, max_corr: float = MAX_CORR,
           vif_limit: float = MAX_VIF, limit: int = MAX_CANDIDATES) -> list[str]:
    """Duyệt theo IV giảm dần, loại biến trùng thông tin (tương quan WoE, VIF)."""
    chosen: list[str] = []
    for name in sorted(iv, key=iv.get, reverse=True):
        if iv[name] < min_iv or len(chosen) >= limit:
            break
        col = woe[name].to_numpy()
        if col.std() == 0:
            continue
        if any(abs(np.corrcoef(col, woe[c].to_numpy())[0, 1]) > max_corr for c in chosen):
            continue
        if max_vif(woe[chosen + [name]].to_numpy()) > vif_limit:
            continue
        chosen.append(name)
    return chosen


def fit_logit(woe: pd.DataFrame, y: np.ndarray, names: list[str], max_features: int = MAX_FEATURES):
    """Hồi quy logistic; loại biến sai dấu rồi bớt dần biến đóng góp nhỏ nhất.

    WoE = ln(tỷ trọng tốt / tỷ trọng xấu) nên hệ số dự báo "xấu" đúng dấu phải âm.
    """
    names = list(names)
    while True:
        model = LogisticRegression(max_iter=2000)
        model.fit(woe[names].to_numpy(), y)
        coef = model.coef_[0]
        if (coef >= 0).any():
            names.pop(int(np.argmax(coef)))
            continue
        if len(names) > max_features:
            weight = np.abs(coef) * woe[names].to_numpy().std(axis=0)
            names.pop(int(np.argmin(weight)))
            continue
        return names, coef, float(model.intercept_[0])


def scaling(pdo: float = PDO, base_score: float = BASE_SCORE, base_odds: float = BASE_ODDS) -> tuple[float, float]:
    """(factor, offset): điểm = offset + factor * ln(odds tốt:xấu)."""
    factor = pdo / np.log(2)
    return float(factor), float(base_score - factor * np.log(base_odds))


def points(woe: np.ndarray, coef: float, intercept: float, n: int) -> np.ndarray:
    """Điểm của một biến; phần hằng số chia đều cho n biến nên tổng điểm = điểm hồ sơ."""
    factor, offset = scaling()
    return -factor * coef * np.asarray(woe) + (offset - factor * intercept) / n


def points_table(binnings: dict, names: list[str], coef: np.ndarray, intercept: float) -> pd.DataFrame:
    rows = []
    for name, beta in zip(names, coef):
        table = bin_table(binnings[name]).drop(index="Totals")
        for _, row in table.iterrows():
            label = row["Bin"]
            label = ", ".join(map(str, label)) if isinstance(label, (list, np.ndarray)) else str(label)
            if label == "Special" and row["Count"] == 0:
                continue
            woe = float(row["WoE"]) if row["Count"] else 0.0
            rows.append({"feature": name, "bin": label, "woe": round(woe, 6),
                         "points": round(float(points(woe, beta, intercept, len(names))), 4),
                         "count_train": int(row["Count"]), "bad_rate_train": round(float(row["Event rate"]), 6)})
    return pd.DataFrame(rows)


def main() -> None:
    features = data.feature_names()
    frame = data.load_frame(features)
    train = data.part(frame, "train")
    y_train = frame.loc[train, "TARGET"].to_numpy().astype(int)

    binnings, iv, woe_train = {}, {}, {}
    for i, name in enumerate(features, 1):
        x = frame.loc[train, name]
        if x.nunique(dropna=True) < 2:
            continue
        binning = fit_binning(x, y_train)
        value = information_value(binning)
        if np.isfinite(value) and value >= MIN_IV:
            binnings[name], iv[name] = binning, value
            woe_train[name] = transform_woe(binning, x)
        if i % 50 == 0:
            print(f"binning {i}/{len(features)}")
    woe_train = pd.DataFrame(woe_train)
    candidates = screen(woe_train, iv)
    names, coef, intercept = fit_logit(woe_train, y_train, candidates)

    woe_all = pd.DataFrame({n: transform_woe(binnings[n], frame[n]) for n in names})
    contrib = pd.DataFrame({n: points(woe_all[n], b, intercept, len(names)) for n, b in zip(names, coef)})
    score = contrib.sum(axis=1).to_numpy()
    pd_hat = 1 / (1 + np.exp(-(intercept + woe_all.to_numpy() @ coef)))

    scores = pd.DataFrame({"SK_ID_CURR": frame["SK_ID_CURR"], "split": frame["split"], "score": score, "pd": pd_hat})
    write_parquet(scores, config.PROC_DIR / "scores_scorecard.parquet")
    contrib.insert(0, "SK_ID_CURR", frame["SK_ID_CURR"])
    write_parquet(contrib, config.PROC_DIR / "scorecard_contributions.parquet")

    out_dir = config.MODELS_DIR / "scorecard"
    out_dir.mkdir(parents=True, exist_ok=True)
    points_table(binnings, names, coef, intercept).to_csv(out_dir / "scorecard_points.csv", index=False,
                                                          encoding="utf-8")
    with (out_dir / "scorecard.pkl").open("wb") as f:
        pickle.dump({"binnings": {n: binnings[n] for n in names}, "coef": coef, "intercept": intercept,
                     "features": names}, f)

    result = {"pdo": PDO, "base_score": BASE_SCORE, "base_odds": BASE_ODDS, "n_features": len(names),
              "n_candidates_iv": len(iv), "n_after_screen": len(candidates),
              "max_vif": max_vif(woe_train[names].to_numpy()), "intercept": intercept}
    for split in ("train", "valid", "holdout"):
        m = data.part(frame, split)
        y = frame.loc[m, "TARGET"].astype(int)
        result[f"auc_{split}"] = auc(y, pd_hat[m])
    hold = data.part(frame, "holdout")
    result["gini_holdout"] = 2 * result["auc_holdout"] - 1
    result["ks_holdout"] = ks(frame.loc[hold, "TARGET"].astype(int), pd_hat[hold])
    result["features"] = [{"feature": n, "iv": round(iv[n], 4), "coef": round(float(b), 4)}
                          for n, b in sorted(zip(names, coef), key=lambda t: -iv[t[0]])]
    write_json(config.METRICS_DIR / "scorecard.json", result)
    print({k: v for k, v in result.items() if k != "features"})
    for f in result["features"]:
        print(f)


if __name__ == "__main__":
    main()
