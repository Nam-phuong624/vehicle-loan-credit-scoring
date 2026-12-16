"""Kiểm định lớp kết cục mô phỏng."""
from __future__ import annotations

import pandas as pd

from f88cs import config
from f88cs.io import write_json


def checks(frame: pd.DataFrame, out: pd.DataFrame, anchor=config.anchor) -> dict:
    bad = frame["TARGET"].to_numpy() == 1
    severe = out["reached_dpd90"] == 1
    kind = frame["collateral_type"].reset_index(drop=True)
    loss = (out["reached_dpd90"] * out["lgd"]).groupby(kind).mean()
    exposure_loss = (out["reached_dpd90"] * (out["ead_vnd"] - out["recovery_vnd"])).groupby(kind).sum()
    principal = frame["principal_vnd"].reset_index(drop=True).groupby(kind).sum()
    return {
        "n_rows": int(len(out)),
        "target_dpd30_mismatch": int(((out["max_dpd"] >= 30).to_numpy() != bad).sum()),
        "share_90_among_bad": float(severe[bad].mean()),
        "share_90_among_bad_by_type": severe[bad].groupby(kind[bad]).mean().round(4).to_dict(),
        "bad_rate_by_type": pd.Series(bad).groupby(kind).mean().round(4).to_dict(),
        "ontime_share": float((out["max_dpd"] == 0).mean()),
        "ontime_share_anchor": anchor("f88_ontime_rate_9m2026"),
        "lgd_mean_by_type": out.loc[severe, "lgd"].groupby(kind[severe]).mean().round(4).to_dict(),
        "loss_rate_by_type": loss.round(6).to_dict(),
        "loss_ratio_car_over_motorbike": float(loss["car"] / loss["motorbike"]),
        "loss_ratio_anchor": anchor("f88_net_writeoff_monthly_car") / anchor("f88_net_writeoff_monthly_motorbike"),
        "net_loss_over_principal_by_type": (exposure_loss / principal).round(6).to_dict(),
        "recovery_over_ead_violations": int((out["recovery_vnd"] > out["ead_vnd"] + 1).sum()),
    }


def render(c: dict) -> str:
    rows = "\n".join(
        f"| {k} | {c['bad_rate_by_type'][k]:.4f} | {c['share_90_among_bad_by_type'][k]:.4f} | "
        f"{c['lgd_mean_by_type'][k]:.4f} | {c['loss_rate_by_type'][k]:.4f} | {c['net_loss_over_principal_by_type'][k]:.4f} |"
        for k in ("motorbike", "car"))
    return f"""# Kiểm định lớp kết cục mô phỏng (SIMULATED)

Sinh bởi `python -m f88cs.synth.outcome.generate`; số liệu ở `reports/metrics/synthetic_outcome.json`.

## Nhất quán với nhãn thật

- Số khoản: {c['n_rows']:,} (chỉ tập train).
- Số dòng lệch giữa TARGET = 1 và max_dpd >= 30: {c['target_dpd30_mismatch']}.
- Tỷ lệ 90+ trong nhóm xấu: {c['share_90_among_bad']:.3f}.
- Tỷ lệ không trễ ngày nào: {c['ontime_share']:.3f} (neo F88 {c['ontime_share_anchor']:.3f}).
- Số khoản thu hồi vượt dư nợ: {c['recovery_over_ead_violations']}.

## Tổn thất theo loại tài sản

| Loại | Tỷ lệ xấu (thật) | Tỷ lệ 90+ trong xấu | LGD TB khi 90+ | Tỷ lệ tổn thất (90+ x LGD) | Tổn thất ròng / gốc |
|---|---:|---:|---:|---:|---:|
{rows}

Tổn thất ô tô / xe máy = {c['loss_ratio_car_over_motorbike']:.3f} (tỷ số xóa nợ ròng tháng F88 công bố: {c['loss_ratio_anchor']:.3f}).

## Giới hạn

- Chênh lệch tổn thất giữa hai loại xe là kết quả được dựng ra để khớp neo, không phải phát hiện từ dữ liệu.
- Chỉ khớp tỷ số giữa hai loại xe, không khớp mức tuyệt đối (neo là tỷ lệ theo tháng trên dư nợ).
- EXT_SOURCE được dùng để chọn khoản nào lên 90+.
- LGD là công thức trên các giả định (khấu hao, ép giá, thời gian, chi phí), không ước lượng từ dữ liệu thu hồi thật.
"""


def write_report(frame: pd.DataFrame, out: pd.DataFrame) -> None:
    c = checks(frame, out)
    write_json(config.METRICS_DIR / "synthetic_outcome.json", c)
    (config.REPORTS_DIR / "outcome_validation.md").write_text(render(c), encoding="utf-8")
