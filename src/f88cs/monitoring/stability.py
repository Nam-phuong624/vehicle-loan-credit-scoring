"""Độ ổn định: PSI của điểm cuối và CSI của các biến quan trọng nhất.

Chạy: python -m f88cs.monitoring.stability
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from f88cs import config
from f88cs.io import read_json, write_json
from f88cs.models import data

BINS = 10
EPS = 1e-6
WATCH, ALERT = 0.10, 0.25
TOP_FEATURES = 20


def psi_from_counts(expected: np.ndarray, actual: np.ndarray, eps: float = EPS) -> float:
    e = expected / expected.sum()
    a = actual / actual.sum()
    return float(np.sum((a - e) * np.log((a + eps) / (e + eps))))


def psi_numeric(expected, actual, bins: int = BINS) -> float:
    """Nhóm theo phân vị của tập chuẩn (khoảng đóng bên phải); giá trị thiếu là một nhóm riêng."""
    e, a = np.asarray(expected, float), np.asarray(actual, float)
    edges = np.unique(np.quantile(e[~np.isnan(e)], np.linspace(0, 1, bins + 1)[1:-1]))
    k = len(edges) + 1

    def counts(x: np.ndarray) -> np.ndarray:
        missing = np.isnan(x)
        body = np.bincount(np.searchsorted(edges, x[~missing], side="left"), minlength=k)
        return np.append(body, missing.sum()).astype(float)

    ce, ca = counts(e), counts(a)
    keep = (ce + ca) > 0
    return psi_from_counts(ce[keep], ca[keep])


def psi_categorical(expected: pd.Series, actual: pd.Series) -> float:
    e = expected.astype(object).fillna("(thiếu)").value_counts()
    a = actual.astype(object).fillna("(thiếu)").value_counts()
    keys = e.index.union(a.index)
    return psi_from_counts(e.reindex(keys, fill_value=0).to_numpy(float), a.reindex(keys, fill_value=0).to_numpy(float))


def status(value: float) -> str:
    return "ổn định" if value < WATCH else ("theo dõi" if value < ALERT else "cảnh báo")


def diagnose(csi: dict) -> dict:
    """Với biến vượt ngưỡng cảnh báo: tính lại CSI chỉ trên vay tiền mặt để tách phần do cơ cấu sản phẩm."""
    drifted = [f for f, v in csi.items() if v >= ALERT]
    if not drifted:
        return {}
    frame = data.load_frame(sorted(set(drifted) | {"NAME_CONTRACT_TYPE"}))
    contract = frame["NAME_CONTRACT_TYPE"].astype(str)
    revolving = contract.eq("Revolving loans")
    out = {}
    for name in drifted:
        if frame[name].dtype.kind not in "fiu":
            continue
        cash = frame[~revolving]
        out[name] = {
            "csi": csi[name],
            "csi_cash_loans_only": psi_numeric(cash.loc[cash["split"] == "train", name], cash.loc[cash["split"] == "test", name]),
            "revolving_share_train": float(revolving[frame["split"] == "train"].mean()),
            "revolving_share_test": float(revolving[frame["split"] == "test"].mean()),
            "median_cash_train": float(cash.loc[cash["split"] == "train", name].median()),
            "median_cash_test": float(cash.loc[cash["split"] == "test", name].median()),
        }
    return out


def render(r: dict) -> str:
    rows = "\n".join(f"| {f} | {v:.4f} | {status(v)} |" for f, v in r["csi"].items())
    notes = "\n".join(
        f"- `{f}`: CSI {d['csi']:.2f}, tính riêng trên vay tiền mặt còn {d['csi_cash_loans_only']:.2f}. Vay quay vòng chiếm "
        f"{d['revolving_share_train']:.1%} ở train và {d['revolving_share_test']:.1%} ở application_test. Trung vị trên vay "
        f"tiền mặt: {d['median_cash_train']:.1f} (train), {d['median_cash_test']:.1f} (application_test)."
        for f, d in r.get("diagnosis", {}).items())
    diagnosis = f"""
## Biến vượt ngưỡng cảnh báo

{notes}

Cơ cấu sản phẩm không giải thích được phần lớn độ lệch nếu CSI trên vay tiền mặt vẫn cao. Tỷ số khoản vay trên kỳ trả
phản ánh kỳ hạn và lãi suất của gói vay, nên nhiều khả năng hai tệp được chào các gói khác nhau (dữ liệu không có ngày nộp
đơn để khẳng định). Trước khi dùng mô hình cho tệp hồ sơ mới: rà bảng giá sản phẩm, và thử huấn luyện lại không dùng biến
này để xem mô hình phụ thuộc vào nó bao nhiêu. PSI điểm cuối vẫn ở mức ổn định.
""" if notes else ""
    return f"""# Giám sát độ ổn định

Sinh bởi `python -m f88cs.monitoring.stability`; số liệu ở `reports/metrics/stability.json`.

## Hiện trạng (chuẩn = train)

| So sánh | PSI điểm cuối | Đánh giá |
|---|---:|---|
| train và application_test | {r['psi_score_train_vs_test']:.4f} | {status(r['psi_score_train_vs_test'])} |
| train và valid | {r['psi_score_train_vs_valid']:.4f} | {status(r['psi_score_train_vs_valid'])} |
| train và holdout | {r['psi_score_train_vs_holdout']:.4f} | {status(r['psi_score_train_vs_holdout'])} |

application_test là tập hồ sơ riêng nhưng không có ngày nộp đơn, nên đây **không phải** đo trôi theo thời gian.

## CSI của {len(r['csi'])} biến quan trọng nhất (train và application_test)

| Biến | CSI | Đánh giá |
|---|---:|---|
{rows}
{diagnosis}
## Ngưỡng cảnh báo đề xuất

| Chỉ số | Theo dõi | Hành động |
|---|---|---|
| PSI điểm | từ {WATCH} | từ {ALERT}: dừng nới ngưỡng, rà nguyên nhân, cân nhắc hiệu chỉnh lại |
| CSI từng biến | từ {WATCH} | từ {ALERT}: kiểm nguồn dữ liệu trước, rồi mới xét mô hình |
| Tỷ lệ duyệt | lệch 5 điểm % so với kế hoạch | lệch 10 điểm % |
| FPD30 của giải ngân mới | cao hơn dự báo 20% | cao hơn dự báo 40% |

Ngưỡng PSI/CSI là quy ước phổ biến trong ngành; ngưỡng tỷ lệ duyệt và FPD30 là đề xuất của dự án.

## Quy trình hằng tháng

1. **Ngày 5:** chạy PSI điểm và CSI trên hồ sơ nộp trong tháng trước, so với tập phát triển.
2. **Ngày 10:** đối chiếu tỷ lệ duyệt, tỷ lệ cầm ô tô/xe máy, phân phối điểm theo vùng và phòng giao dịch.
3. **Khi đủ tuổi nợ:** FPD30 theo lô giải ngân; 90+ và thu hồi theo lô sau 6 tháng.
4. **Hằng quý:** AUC/KS và bảng hiệu chỉnh PD trên lô đã đủ tuổi; so với mô hình đối chứng (scorecard).
5. **Kích hoạt huấn luyện lại** khi PSI từ {ALERT}, hoặc AUC giảm quá 0.03, hoặc tỷ lệ xấu thực tế lệch PD trung bình quá 20%
   trong 2 kỳ liên tiếp.
6. Ghi biên bản: chỉ số, người xem, quyết định.
"""


def main() -> None:
    scores = pd.read_parquet(config.PROC_DIR / "pd_final.parquet", columns=["split", "score_final"])
    by = {s: g["score_final"].to_numpy() for s, g in scores.groupby("split")}
    top = pd.read_csv(config.REPORTS_DIR / "shap_top20.csv")["feature"].head(TOP_FEATURES).tolist()
    frame = data.load_frame(top)
    train, test = frame[frame["split"] == "train"], frame[frame["split"] == "test"]
    csi = {}
    for name in top:
        if frame[name].dtype.kind in "fiu":
            csi[name] = psi_numeric(train[name], test[name])
        else:
            csi[name] = psi_categorical(train[name], test[name])
    result = {
        "psi_score_train_vs_test": psi_numeric(by["train"], by["test"]),
        "psi_score_train_vs_valid": psi_numeric(by["train"], by["valid"]),
        "psi_score_train_vs_holdout": psi_numeric(by["train"], by["holdout"]),
        "psi_bins": BINS, "csi": dict(sorted(csi.items(), key=lambda kv: -kv[1])),
        "watch_threshold": WATCH, "alert_threshold": ALERT,
        "final_model": read_json(config.METRICS_DIR / "calibration.json")["final_model"],
    }
    result["diagnosis"] = diagnose(result["csi"])
    write_json(config.METRICS_DIR / "stability.json", result)
    (config.REPORTS_DIR / "monitoring.md").write_text(render(result), encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
