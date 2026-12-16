"""Chọn mô hình cuối, hiệu chỉnh PD trên valid, quy đổi điểm.

Chạy: python -m f88cs.models.calibrate
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import StratifiedKFold  # noqa: E402

from f88cs import config  # noqa: E402
from f88cs.io import read_json, write_json, write_parquet  # noqa: E402
from f88cs.models import data  # noqa: E402
from f88cs.models.metrics import auc  # noqa: E402
from f88cs.models.scorecard import scaling  # noqa: E402


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_platt(p: np.ndarray, y: np.ndarray):
    model = LogisticRegression(max_iter=1000).fit(logit(p)[:, None], y)
    return lambda q: model.predict_proba(logit(q)[:, None])[:, 1]


def fit_isotonic(p: np.ndarray, y: np.ndarray):
    model = IsotonicRegression(out_of_bounds="clip").fit(p, y)
    return lambda q: np.clip(model.predict(q), 1e-4, 1 - 1e-4)


CALIBRATORS = {"platt": fit_platt, "isotonic": fit_isotonic}


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def reliability_table(y: np.ndarray, p: np.ndarray, bins: int = 10) -> pd.DataFrame:
    """10 nhóm phân vị PD: số hồ sơ, PD trung bình, tỷ lệ xấu thật."""
    df = pd.DataFrame({"y": np.asarray(y, float), "p": np.asarray(p, float)})
    df["bin"] = pd.qcut(df["p"].rank(method="first"), bins, labels=False)
    return df.groupby("bin").agg(n=("y", "size"), observed=("y", "mean"), predicted=("p", "mean")).reset_index()


def ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    t = reliability_table(y, p, bins)
    return float((t["n"] * (t["observed"] - t["predicted"]).abs()).sum() / t["n"].sum())


def choose_method(p: np.ndarray, y: np.ndarray, seed: int) -> tuple[str, dict]:
    """So Brier out-of-fold ngay trên valid; isotonic phải hơn rõ mới được chọn thay Platt."""
    scores = {}
    for name, fit in CALIBRATORS.items():
        out = np.zeros(len(p))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(p, y):
            out[te] = fit(p[tr], y[tr])(p[te])
        scores[name] = brier(y, out)
    method = "isotonic" if scores["isotonic"] < scores["platt"] - 1e-4 else "platt"
    return method, scores


def score_from_pd(p: np.ndarray) -> np.ndarray:
    """Cùng thang với scorecard: 600 điểm tại odds tốt:xấu 50:1, PDO 20."""
    factor, offset = scaling()
    return offset + factor * np.log((1 - p) / p)


def final_candidate(sequence: dict) -> tuple[str, str]:
    """(tên mô hình, cột điểm thô) theo quyết định KEEP/DROP của mô hình chuỗi."""
    return ("blend", "pd_blend") if sequence["decision"] == "KEEP" else ("lightgbm", "pd")


def plot_reliability(raw: pd.DataFrame, cal: pd.DataFrame, path) -> None:
    fig, ax = plt.subplots(figsize=(5.5, 5))
    top = float(max(cal["predicted"].max(), cal["observed"].max(), raw["predicted"].max())) * 1.05
    ax.plot([0, top], [0, top], "--", color="grey", lw=1, label="hiệu chỉnh hoàn hảo")
    ax.plot(raw["predicted"], raw["observed"], "o-", label="trước hiệu chỉnh")
    ax.plot(cal["predicted"], cal["observed"], "s-", label="sau hiệu chỉnh")
    ax.set_xlabel("PD dự báo trung bình")
    ax.set_ylabel("Tỷ lệ xấu quan sát")
    ax.set_title("Độ tin cậy trên holdout (10 nhóm)")
    ax.legend()
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main() -> None:
    sequence = read_json(config.METRICS_DIR / "sequence.json")
    name, column = final_candidate(sequence)
    source = "scores_sequence.parquet" if name == "blend" else "scores_lgbm.parquet"
    frame = data.load_frame([])
    ids = frame["SK_ID_CURR"].to_numpy()
    raw = pd.read_parquet(config.PROC_DIR / source).set_index("SK_ID_CURR").loc[ids, column].to_numpy()

    y = frame["TARGET"].fillna(0).to_numpy().astype(int)
    valid, hold = data.part(frame, "valid"), data.part(frame, "holdout")
    method, cv_brier = choose_method(raw[valid], y[valid], config.seed())
    pd_final = CALIBRATORS[method](raw[valid], y[valid])(raw)

    write_parquet(pd.DataFrame({"SK_ID_CURR": ids, "split": frame["split"], "pd_final": pd_final,
                                "score_final": score_from_pd(pd_final), "model_source": f"{name}+{method}"}),
                  config.PROC_DIR / "pd_final.parquet")
    table = reliability_table(y[hold], pd_final[hold])
    plot_reliability(reliability_table(y[hold], raw[hold]), table, config.FIGURES_DIR / "reliability.png")

    scorecard = read_json(config.METRICS_DIR / "scorecard.json")
    lgbm = read_json(config.METRICS_DIR / "lgbm.json")
    reason = (f"Mô hình chuỗi {sequence['decision']}; "
              + ("dùng blend LightGBM + GRU." if name == "blend" else "dùng LightGBM.")
              + " LightGBM hơn scorecard trên holdout; scorecard giữ làm mô hình đối chứng giải thích được.")
    write_json(config.METRICS_DIR / "calibration.json", {
        "final_model": name, "reason": reason, "method": method, "cv_brier_valid": cv_brier,
        "ece_holdout": ece(y[hold], pd_final[hold]), "ece_holdout_uncalibrated": ece(y[hold], raw[hold]),
        "brier_holdout": brier(y[hold], pd_final[hold]), "brier_holdout_uncalibrated": brier(y[hold], raw[hold]),
        "mean_pd_holdout": float(pd_final[hold].mean()), "observed_rate_holdout": float(y[hold].mean()),
        "auc_holdout": auc(y[hold], pd_final[hold]), "auc_holdout_scorecard": scorecard["auc_holdout"],
        "auc_holdout_lgbm": lgbm["auc_holdout"],
        "reliability": table.round(6).to_dict("records"),
    })
    print(read_json(config.METRICS_DIR / "calibration.json"))


if __name__ == "__main__":
    main()
