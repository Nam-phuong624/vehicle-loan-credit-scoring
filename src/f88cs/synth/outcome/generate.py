"""R-OUT-01..06: sinh syn_outcome cho tập train.

Chạy: python -m f88cs.synth.outcome.generate
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from f88cs import config
from f88cs.io import connect, write_parquet
from f88cs.synth.common import rule_rng


def ead_at_default(principal: np.ndarray, term: np.ndarray, window: float,
                   rng: np.random.Generator | None = None) -> np.ndarray:
    """R-OUT-04: trả gốc đều, vỡ nợ ở một kỳ ngẫu nhiên trong phần đầu kỳ hạn."""
    rng = rng or rule_rng("R-OUT-04")
    last = np.maximum(np.ceil(term * window), 1)
    period = np.floor(rng.random(len(term)) * last) + 1
    return np.round(principal * (1 - (period - 1) / term))


def expected_lgd(ead: np.ndarray, value: np.ndarray, p_repo: float, haircut: float) -> np.ndarray:
    return 1 - p_repo * np.minimum(1.0, value * (1 - haircut) / ead)


def dpd90_rates(bad: np.ndarray, is_car: np.ndarray, lgd_if_90: np.ndarray, overall_share: float,
                loss_ratio: float) -> tuple[float, float]:
    """Xác suất lên 90+ của (xe máy, ô tô) trong nhóm xấu.

    Chọn sao cho tỷ lệ 90+ chung = overall_share và tổn thất ô tô / xe máy = loss_ratio.
    """
    br_m, br_c = bad[~is_car].mean(), bad[is_car].mean()
    lgd_m, lgd_c = lgd_if_90[bad & ~is_car].mean(), lgd_if_90[bad & is_car].mean()
    rel = loss_ratio * (br_m * lgd_m) / (br_c * lgd_c)
    car_among_bad = is_car[bad].mean()
    p_moto = overall_share / (1 - car_among_bad + car_among_bad * rel)
    return float(p_moto), float(p_moto * rel)


def pick_severe(bad: np.ndarray, is_car: np.ndarray, ext: np.ndarray, rates: tuple[float, float],
                weight: float, rng: np.random.Generator | None = None) -> np.ndarray:
    """R-OUT-03: lấy đúng số lượng 90+ mỗi loại xe, ưu tiên điểm ngoài thấp (Gumbel top-k)."""
    rng = rng or rule_rng("R-OUT-03")
    z = np.where(np.isnan(ext), np.nanmean(ext), ext)
    z = (z - z.mean()) / z.std()
    key = -weight * z + rng.gumbel(size=len(z))
    out = np.zeros(len(bad), dtype=bool)
    for car, rate in ((False, rates[0]), (True, rates[1])):
        idx = np.flatnonzero(bad & (is_car == car))
        n = int(round(rate * len(idx)))
        if n:
            out[idx[np.argsort(-key[idx], kind="stable")[:n]]] = True
    return out


def days_past_due(bad: np.ndarray, severe: np.ndarray, ontime_rate: float,
                  rng: np.random.Generator | None = None) -> np.ndarray:
    """R-OUT-01: khoản tốt trễ tối đa 29 ngày; khoản xấu 30-89 hoặc 90+."""
    rng = rng or rule_rng("R-OUT-01")
    n = len(bad)
    share_bad = bad.mean()
    late_among_good = float(np.clip((1 - ontime_rate - share_bad) / (1 - share_bad), 0.0, 1.0))
    minor = np.minimum(rng.geometric(0.15, size=n), 29)
    dpd = np.where(rng.random(n) < late_among_good, minor, 0)
    dpd = np.where(bad, rng.integers(30, 90, size=n), dpd)
    return np.where(severe, 90 + np.minimum(rng.geometric(1 / 45, size=n), 270), dpd).astype(int)


def recover(severe: np.ndarray, ead: np.ndarray, value: np.ndarray, p_repo: float, haircut: float,
            rng: np.random.Generator | None = None) -> np.ndarray:
    """R-OUT-05: thu hồi được xe thì thu min(dư nợ, giá thanh lý)."""
    rng = rng or rule_rng("R-OUT-05")
    got = severe & (rng.random(len(ead)) < p_repo)
    return np.where(got, np.floor(np.minimum(ead, value * (1 - haircut))), 0.0)


def generate(frame: pd.DataFrame, anchor=config.anchor) -> pd.DataFrame:
    """frame: SK_ID_CURR, TARGET, ext_source, collateral_type, market_value_vnd, principal_vnd, term_months."""
    bad = frame["TARGET"].to_numpy() == 1
    is_car = (frame["collateral_type"] == "car").to_numpy()
    value = frame["market_value_vnd"].to_numpy(dtype=float)
    p_repo, haircut = anchor("repossession_success_rate"), anchor("liquidation_haircut")
    ead = ead_at_default(frame["principal_vnd"].to_numpy(dtype=float), frame["term_months"].to_numpy(dtype=float),
                         anchor("gen_default_window_share"))
    loss_ratio = anchor("f88_net_writeoff_monthly_car") / anchor("f88_net_writeoff_monthly_motorbike")
    rates = dpd90_rates(bad, is_car, expected_lgd(ead, value, p_repo, haircut),
                        anchor("gen_share_90_among_bad"), loss_ratio)
    severe = pick_severe(bad, is_car, frame["ext_source"].to_numpy(dtype=float), rates,
                         anchor("gen_severity_ext_weight"))
    dpd = days_past_due(bad, severe, anchor("f88_ontime_rate_9m2026"))
    recovery = recover(severe, ead, value, p_repo, haircut)
    lgd = np.where(severe, np.clip((ead - recovery) / ead, 0, 1), 0.0)
    return pd.DataFrame({"SK_ID_CURR": frame["SK_ID_CURR"].astype("int64"), "max_dpd": dpd,
                         "reached_dpd30": (dpd >= 30).astype(int), "reached_dpd90": severe.astype(int),
                         "ead_vnd": ead, "recovery_vnd": recovery, "lgd": lgd})


def load_inputs() -> pd.DataFrame:
    collateral = (config.SYN_DIR / "syn_collateral.parquet").as_posix()
    loan = (config.SYN_DIR / "syn_loan.parquet").as_posix()
    con = connect(read_only=True)
    try:
        return con.execute(f"""
            SELECT a.SK_ID_CURR, a.TARGET,
                   list_avg([x FOR x IN [a.EXT_SOURCE_1, a.EXT_SOURCE_2, a.EXT_SOURCE_3] IF x IS NOT NULL]) AS ext_source,
                   c.collateral_type, c.market_value_vnd, l.principal_vnd, l.term_months
            FROM raw_application_train a
            JOIN read_parquet('{collateral}') c USING (SK_ID_CURR)
            JOIN read_parquet('{loan}') l USING (SK_ID_CURR)
            ORDER BY a.SK_ID_CURR""").df()
    finally:
        con.close()


def main() -> None:
    from f88cs.synth.outcome import validate

    frame = load_inputs()
    out = generate(frame)
    write_parquet(out, config.SYN_DIR / "syn_outcome.parquet")
    print(f"syn_outcome: {len(out):,} dòng")
    validate.write_report(frame, out)


if __name__ == "__main__":
    main()
