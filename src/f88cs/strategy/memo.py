"""Viết memo cho người ra quyết định từ kết quả chiến lược."""
from __future__ import annotations

import pandas as pd

LABELS = {
    "f88_effective_rate_example": "Lãi suất hiệu dụng/năm (gồm phí)",
    "strategy_interest_realisation": "Tỷ lệ lãi phí thực thu so với hợp đồng",
    "strategy_funding_cost_annual": "Chi phí vốn/năm",
    "strategy_opex_annual_ratio": "Chi phí vận hành/năm trên dư nợ",
    "strategy_origination_cost_vnd": "Chi phí giải ngân mỗi hồ sơ (VND)",
    "repossession_success_rate": "Tỷ lệ thu hồi được xe",
    "liquidation_haircut": "Mức giảm giá khi thanh lý",
    "motorbike_depreciation_annual": "Khấu hao xe máy/năm",
    "car_depreciation_annual": "Khấu hao ô tô/năm",
    "recovery_months_mean": "Số tháng tới lúc bán được xe",
    "recovery_cost_ratio": "Chi phí thu hồi theo giá bán",
    "recovery_cost_fixed_motorbike_vnd": "Chi phí cố định thu hồi xe máy (VND)",
    "recovery_cost_fixed_car_vnd": "Chi phí cố định thu hồi ô tô (VND)",
    "recovery_unsecured_rate": "Tỷ lệ đòi được khi mất xe",
    "gen_share_90_among_bad": "Tỷ lệ khoản xấu lên 90+",
    "strategy_max_bad_rate": "Trần nợ xấu chấp nhận",
}
KIND = {"motorbike": "Xe máy", "car": "Ô tô"}


def money(x: float) -> str:
    return f"{x / 1e9:,.1f} tỷ"


def number(x: float) -> str:
    return f"{x:,.0f}" if x >= 1000 else f"{x:g}"


def render(r: dict, table: pd.DataFrame) -> str:
    seg = "\n".join(
        f"| {KIND[k]} | {v['approval_rate']:.1%} | {v['bad_rate']:.2%} | {money(v['principal_vnd'])} | "
        f"{v['loss_over_principal']:.2%} | {v['profit_over_principal']:.1%} |" for k, v in r["segments"].items())
    cut = "\n".join(
        f"| {int(x.score_cutoff)} | {x.approval_rate:.1%} | {x.bad_rate_approved:.2%} | {money(x.expected_loss_vnd)} | "
        f"{money(x.expected_profit_vnd)} |" for x in table.itertuples())
    sens = []
    for name, label in LABELS.items():
        for side in ("low", "high"):
            s = r["sensitivity"][name][side]
            sens.append(f"| {label} | {number(s['value'])} | {s['cutoff']} | {s['approval_rate']:.1%} | "
                        f"{s['bad_rate']:.2%} | {money(s['profit_vnd'])} |")
    adverse = r["sensitivity"]["all_adverse"]
    every, best = r["approve_all"], r["profit_max_unconstrained"]
    ltv_rows = "\n".join(
        f"| {KIND[x['collateral_type']]} | {x['ltv_band']} | {x['n']:,} | {x['mean_pd']:.1%} | {x['mean_term_months']:.0f} | "
        f"{x['lgd_at_90']:.1%} | {x['annual_loss_rate']:.2%} | {x['annual_return']:.1%} |" for x in r["collateral_effect"])
    comp = r["model_comparison"]
    comp_rows = "\n".join(
        f"| {x['bad_rate']:.2%} | {x['lightgbm']:.1%} | {x['scorecard']:.1%} | {(x['lightgbm'] - x['scorecard']) * 100:+.1f} điểm % |"
        for x in comp["approval_at_bad_rate"])
    vol = comp["same_volume"]
    gain = vol["lightgbm"]["realised_profit_vnd"] - vol["scorecard"]["realised_profit_vnd"]
    profile = "; ".join(
        f"{KIND[k].lower()}: lên 90+ {v['p_90_given_bad']:.1%}, LGD khi 90+ {v['lgd_at_90']:.1%}, LGD gộp {v['lgd']:.1%}"
        for k, v in r["recovery_profile"].items())
    stress = r["sensitivity"]["loss_at_f88_provision_level"]
    if best["cutoff"] == r["recommended_cutoff"]:
        driver = ("Điểm quan trọng cho người quyết định: ngưỡng đề xuất cũng là ngưỡng cho lợi nhuận cao nhất, nên trần nợ "
                  "xấu chưa phải ràng buộc.")
    else:
        driver = ("Điểm quan trọng cho người quyết định: với giả định cơ sở, **trần nợ xấu mới là thứ quyết định ngưỡng**, "
                  "không phải lợi nhuận. Chênh lệch lợi nhuận giữa hai dòng đầu là cái giá của khẩu vị rủi ro; ban điều "
                  "hành cần chọn trần này.")
    return f"""# Memo: ngưỡng duyệt khoản vay cầm cố đăng ký xe

> Sinh bởi `python -m f88cs.strategy.cutoff`; số liệu ở `reports/metrics/strategy.json` và
> `reports/tables/cutoff_table.csv`. Người vay là khách Home Credit, khoản vay và tài sản bảo đảm là **SIMULATED**.
> Đây là khung phân tích, chưa phải bằng chứng về lợi nhuận của một danh mục thật.

## Khuyến nghị

**Duyệt hồ sơ có điểm từ {r['recommended_cutoff']} trở lên.** Trên holdout: tỷ lệ duyệt {r['approval_rate']:.1%}, tỷ lệ
nợ xấu trong nhóm được duyệt {r['bad_rate']:.2%}, lợi nhuận kỳ vọng {money(r['profit_vnd'])} VND.

So sánh:

| Phương án | Ngưỡng | Tỷ lệ duyệt | Nợ xấu | Lợi nhuận kỳ vọng |
|---|---:|---:|---:|---:|
| Đề xuất (nợ xấu <= {r['max_bad_rate']:.0%}) | {r['recommended_cutoff']} | {r['approval_rate']:.1%} | {r['bad_rate']:.2%} | {money(r['profit_vnd'])} |
| Lợi nhuận cao nhất, không ràng buộc | {best['cutoff']} | {best['approval_rate']:.1%} | {best['bad_rate']:.2%} | {money(best['profit_vnd'])} |
| Duyệt tất cả | {every['cutoff']} | {every['approval_rate']:.1%} | {every['bad_rate']:.2%} | {money(every['profit_vnd'])} |

{driver}

**Cảnh báo:** tổn thất mô phỏng chỉ khoảng {stress['model_annual_loss_rate']:.2%} dư nợ mỗi năm, trong khi chi phí dự phòng
F88 2025 tương đương {stress['f88_annual_provision_rate']:.1%}. Lợi nhuận ở bảng trên vì vậy **cao hơn thực tế**. Khi nhân tổn
thất từng khoản x{stress['loss_multiplier']:.0f} (chặn ở dư nợ lúc vỡ) để tiến tới mức đó, ngưỡng thành {stress['cutoff']}, duyệt {stress['approval_rate']:.1%}, lợi nhuận
{money(stress['profit_vnd'])} VND (giữ ngưỡng đề xuất: {money(stress['profit_at_base_cutoff_vnd'])}). Nếu tổn thất thực tế gần mức này,
nên bắt đầu ở ngưỡng chặt hơn đó.

### Theo loại tài sản (ở ngưỡng đề xuất)

| Tài sản | Tỷ lệ duyệt | Nợ xấu | Tổng giải ngân (VND) | Tổn thất / giải ngân | Lợi nhuận / giải ngân |
|---|---:|---:|---:|---:|---:|
{seg}

Thu hồi: {profile}. Ô tô tổn thất thấp hơn chủ yếu vì ít đi tiếp lên 90+, điều này được dựng theo số xóa nợ ròng F88
công bố chứ không phải học từ dữ liệu.

### Tài sản bảo đảm tác động thế nào (holdout, duyệt tất cả)

| Tài sản | LTV | Số hồ sơ | PD | Kỳ hạn TB (tháng) | LGD khi 90+ | Tổn thất/năm trên dư nợ | Lợi nhuận/năm trên dư nợ |
|---|---|---:|---:|---:|---:|---:|---:|
{ltv_rows}

LTV cao làm LGD tăng. PD không tăng theo LTV, còn kỳ hạn thì dài ra, nên số tổng cả đời khoản vay dễ gây hiểu nhầm; hai
cột cuối đã quy về một năm.

LGD tính riêng cho từng khoản từ giá xe, tuổi xe, thời gian thu hồi và chi phí (`docs/synthetic_rules.md`, R-OUT-05).
Đây là công thức trên giả định, chưa ước lượng từ dữ liệu thu hồi thật.

### Bảng ngưỡng (holdout)

| Ngưỡng điểm | Tỷ lệ duyệt | Nợ xấu | Tổn thất kỳ vọng | Lợi nhuận kỳ vọng |
|---:|---:|---:|---:|---:|
{cut}

## Mô hình phức tạp hơn đáng giá bao nhiêu

Tỷ lệ duyệt trên holdout khi giữ cùng mức nợ xấu (tính bằng nhãn thật):

| Nợ xấu tối đa | LightGBM | Scorecard | Chênh |
|---:|---:|---:|---:|
{comp_rows}

Khi hai mô hình cùng duyệt {vol['lightgbm']['n']:,} hồ sơ:

| Nhóm | Số hồ sơ | Nợ xấu thật | Lợi nhuận theo kết cục thật (VND) |
|---|---:|---:|---:|
| LightGBM duyệt | {vol['lightgbm']['n']:,} | {vol['lightgbm']['bad_rate']:.2%} | {money(vol['lightgbm']['realised_profit_vnd'])} |
| Scorecard duyệt | {vol['scorecard']['n']:,} | {vol['scorecard']['bad_rate']:.2%} | {money(vol['scorecard']['realised_profit_vnd'])} |
| Chỉ LightGBM nhận | {vol['only_lightgbm']['n']:,} | {vol['only_lightgbm']['bad_rate']:.2%} | {money(vol['only_lightgbm']['realised_profit_vnd'])} |
| Chỉ scorecard nhận | {vol['only_scorecard']['n']:,} | {vol['only_scorecard']['bad_rate']:.2%} | {money(vol['only_scorecard']['realised_profit_vnd'])} |

Chênh lợi nhuận ở cùng số hồ sơ: {money(gain)} VND trên tập holdout (khoản vay mô phỏng). Đây là cái để cân với chi phí
vận hành và giải trình một mô hình khó đọc hơn. Phần nợ xấu là nhãn thật, phần tiền phụ thuộc giả định.

## Giả định

- PD đã hiệu chỉnh là xác suất trễ từ 30 ngày. Tổn thất = PD x (tỷ lệ lên 90+ x LGD khi 90+) x dư nợ lúc vỡ.
- Doanh thu = lãi phí theo lịch trả đều x tỷ lệ thực thu; khoản xấu chỉ thu lãi tới lúc vỡ.
- Trừ chi phí vốn, chi phí vận hành theo dư nợ bình quân và chi phí giải ngân. Chưa tính thuế, vốn chủ, trả trước hạn
  riêng lẻ, chi phí thu hồi.
- Chi phí vận hành suy từ CIR, lãi trước thuế và chi phí dự phòng F88 2025 (báo chí dẫn lại). Chi phí vốn, tỷ lệ thực
  thu, chi phí giải ngân, trần nợ xấu là **giả định** (mục `strategy_*` trong `config/anchors.yaml`). Phải thay bằng số
  của đơn vị trước khi dùng.
- Ngưỡng được chọn trên tập valid rồi mới báo cáo trên holdout.

## Độ nhạy

Mỗi dòng đổi một giả định sang cận thấp hoặc cao; ngưỡng được chọn lại theo cùng luật.

| Giả định | Giá trị | Ngưỡng | Tỷ lệ duyệt | Nợ xấu | Lợi nhuận kỳ vọng |
|---|---:|---:|---:|---:|---:|
{chr(10).join(sens)}

**Tất cả bất lợi cùng lúc:** ngưỡng {adverse['cutoff']}, duyệt {adverse['approval_rate']:.1%}, lợi nhuận {money(adverse['profit_vnd'])}
(giữ ngưỡng đề xuất thì lợi nhuận {money(adverse['profit_at_base_cutoff_vnd'])}).

## Việc cần làm trước khi áp dụng

1. Kiểm định lại trên hồ sơ cầm cố thật có ngày nộp đơn (out-of-time).
2. Thay các giả định chi phí và thu hồi bằng số thực tế.
3. Chạy thử song song (champion/challenger) và theo dõi theo `reports/monitoring.md`.
"""
