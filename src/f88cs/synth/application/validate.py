"""Kiểm định lớp mô phỏng lúc nộp đơn: thứ hạng, khớp neo, ràng buộc logic."""
from __future__ import annotations

import pandas as pd

from f88cs import config
from f88cs.io import write_json


def spearman(a, b) -> float:
    return float(pd.Series(a).rank().corr(pd.Series(b).rank()))


def checks(app: pd.DataFrame, frames: dict[str, pd.DataFrame], anchor=config.anchor) -> dict:
    cust, col, loan = frames["syn_customer_vn"], frames["syn_collateral"], frames["syn_loan"]
    car = (col["collateral_type"] == "car").to_numpy()
    owner = (app["FLAG_OWN_CAR"] == "Y").to_numpy()
    age = app["OWN_CAR_AGE"].to_numpy(dtype=float)
    known = car & ~pd.isna(age)
    by_segment = loan["principal_vnd"].groupby(col["vehicle_segment"]).median()
    rating = app["REGION_RATING_CLIENT"].to_numpy()
    return {
        "n_rows": int(len(app)),
        "keys_match": bool(all((df["SK_ID_CURR"].to_numpy() == app["SK_ID_CURR"].to_numpy()).all()
                               and df["SK_ID_CURR"].is_unique for df in frames.values())),
        "spearman_income": spearman(cust["income_vnd_month"], app["AMT_INCOME_TOTAL"]),
        "spearman_ltv_burden": spearman(loan["ltv"], app["AMT_CREDIT"] / app["AMT_INCOME_TOTAL"]),
        "income_mean_vnd": float(cust["income_vnd_month"].mean()),
        "income_mean_anchor_vnd": anchor("borrower_income_mean_vnd"),
        "income_p90_over_p10": float(cust["income_vnd_month"].quantile(0.9) / cust["income_vnd_month"].quantile(0.1)),
        "region_share": cust["region_code"].value_counts(normalize=True).round(4).to_dict(),
        "region_share_anchor": anchor("region_population_shares"),
        "region_mean_rating": pd.Series(rating).groupby(cust["region_code"].to_numpy()).mean().round(3).to_dict(),
        "urban_share": float(cust["urban_flag"].mean()),
        "car_share": float(car.mean()),
        "car_share_among_owners": float(car[owner].mean()),
        "car_without_real_car": int((car & ~owner).sum()),
        "car_age_mismatch": int((abs(col["vehicle_age_years"].to_numpy()[known] - age[known]) > 1e-6).sum()),
        "over_max_ltv": int((loan["principal_vnd"] > anchor("f88_max_ltv") * col["market_value_vnd"] + 1).sum()),
        "over_max_loan": int((loan["principal_vnd"] > anchor("f88_max_loan_vnd") + 1).sum()),
        "ltv_mean": float(loan["ltv"].mean()),
        "ltv_mean_anchor": anchor("f88_avg_ltv"),
        "term_median": float(loan["term_months"].median()),
        "motorbike_age_median": float(col.loc[~car, "vehicle_age_years"].median()),
        "apr_mean_motorbike": float(loan.loc[~car, "apr_effective"].mean()),
        "apr_mean_car": float(loan.loc[car, "apr_effective"].mean()),
        "principal_median_by_segment_vnd": {k: float(v) for k, v in by_segment.items()},
    }


def render(c: dict, loan_ref: dict) -> str:
    regions = "\n".join(
        f"| {r} | {c['region_share_anchor'][r]:.4f} | {c['region_share'].get(r, 0):.4f} | {c['region_mean_rating'][r]:.3f} |"
        for r in c["region_share_anchor"])
    seg = "\n".join(f"| {k} | {v / 1e6:.1f} |" for k, v in c["principal_median_by_segment_vnd"].items())
    ref = "; ".join(f"{k}: {lo / 1e6:.0f}-{hi / 1e6:.0f} triệu" for k, (lo, hi) in loan_ref.items())
    return f"""# Kiểm định lớp dữ liệu mô phỏng lúc nộp đơn (SIMULATED)

Sinh bởi `python -m f88cs.synth.application.generate`; số liệu ở `reports/metrics/synthetic_application.json`.
Quy tắc: `docs/synthetic_rules.md`.

## Phủ khóa và thứ hạng

- Số hồ sơ: {c['n_rows']:,} (train + test), khóa khớp và không trùng: {'đạt' if c['keys_match'] else 'KHÔNG'}.
- Spearman(thu nhập VND, AMT_INCOME_TOTAL) = {c['spearman_income']:.4f}.
- Spearman(LTV, AMT_CREDIT / AMT_INCOME_TOTAL) = {c['spearman_ltv_burden']:.4f}.

## Khớp số liệu neo

- Thu nhập trung bình {c['income_mean_vnd'] / 1e6:.2f} triệu/tháng (neo {c['income_mean_anchor_vnd'] / 1e6:.2f}); P90/P10 = {c['income_p90_over_p10']:.2f}.
- Tỷ lệ thành thị {c['urban_share']:.3f}.
- LTV trung bình {c['ltv_mean']:.3f} (neo F88 {c['ltv_mean_anchor']:.3f}).

| Vùng | Tỷ trọng neo | Tỷ trọng sinh | REGION_RATING_CLIENT trung bình |
|---|---:|---:|---:|
{regions}

## Ràng buộc logic (số dòng vi phạm)

- Cầm ô tô nhưng không có ô tô thật: {c['car_without_real_car']}.
- Tuổi ô tô khác OWN_CAR_AGE: {c['car_age_mismatch']}.
- Vượt LTV tối đa: {c['over_max_ltv']}; vượt hạn mức sản phẩm: {c['over_max_loan']}.

## Cơ cấu khoản vay

- Tỷ lệ cầm ô tô {c['car_share']:.3f} (trong nhóm có ô tô {c['car_share_among_owners']:.3f}).
- Kỳ hạn trung vị {c['term_median']:.0f} tháng. Lãi suất thực tế trung bình: xe máy {c['apr_mean_motorbike']:.3f}, ô tô {c['apr_mean_car']:.3f}.

| Phân khúc | Số tiền vay trung vị (triệu VND) |
|---|---:|
{seg}

Đối chiếu hạn mức tham khảo công bố cho xe máy: {ref}.

Trung vị sinh ra cho xe máy thấp hơn các khoảng này. Nguyên nhân nhiều khả năng là giả định tuổi xe máy có hình
dạng giống tuổi ô tô (trung vị {c['motorbike_age_median']:.0f} năm) cộng khấu hao mỗi năm. Tham số được giữ nguyên, không chỉnh cho khớp;
số tiền vay, tổn thất và doanh thu xe máy vì vậy có thể thấp hơn thực tế.

## Điều không nên suy ra

- Các biến này là hàm của cột thật cộng nhiễu, không mang thông tin mới về khả năng trả nợ.
- Không được kết luận LTV hay loại xe dự báo vỡ nợ từ bộ dữ liệu này.
"""


def write_report(app: pd.DataFrame, frames: dict[str, pd.DataFrame]) -> None:
    c = checks(app, frames)
    write_json(config.METRICS_DIR / "synthetic_application.json", c)
    (config.REPORTS_DIR / "synthetic_validation.md").write_text(
        render(c, config.anchor("f88_motorbike_loan_reference_vnd")), encoding="utf-8")
