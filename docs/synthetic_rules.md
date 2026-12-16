# 02. Bộ quy tắc sinh dữ liệu (Synthetic Rule Book)

> Dữ liệu Home Credit thiếu 3 thứ mà bài toán F88 cần: **bối cảnh Việt Nam (VND, vùng)**, **tài sản bảo đảm (xe máy/ô tô)** và **kết cục thu hồi (DPD, thanh lý, LGD)**.
> File này quy định cách sinh 3 phần đó **dựa trên từng dòng dữ liệu thật**, để hai lớp không tách rời.
>
> Mọi tham số lấy từ `config/anchors.yaml` (ghi id anchor trong cột "Neo"; tham số riêng của bộ sinh có tiền tố `gen_`). Seed = `config/params.yaml: seed`.
> Mỗi cột sinh ra phải có một dòng quy tắc trong bảng dưới. Thêm cột mới → thêm dòng quy tắc mới.

## 0. Ba nguyên tắc chống "dữ liệu giả"

1. **Không tạo tín hiệu nhãn ở lớp nộp đơn.** Code trong `src/f88cs/synth/application/` không đọc TARGET. Hệ quả có chủ đích: biến tài sản bảo đảm *không* dự báo được vỡ nợ tốt hơn các cột thật mà chúng dựa vào. Kiểm chứng bằng ablation: AUC(REAL+SYN) − AUC(REAL) ≤ 0.005. Tài sản bảo đảm đi vào bài toán qua **LGD và tổn thất kỳ vọng** (phần chiến lược phê duyệt), không qua PD. Đây là điểm phải nói thẳng khi phỏng vấn.
2. **Kết cục phải nhất quán tuyệt đối với nhãn thật.** TARGET=1 ⇔ max_dpd ≥ 30. Không có ngoại lệ.
3. **Mọi giả định có khoảng low/high** và phần chiến lược phê duyệt phải chạy độ nhạy trên các khoảng đó.

## 1. Lớp khách hàng Việt Nam (R-VN) — `syn_customer_vn`

| Rule | Cột | Quy tắc | Cột thật làm điều kiện | Neo |
|---|---|---|---|---|
| R-VN-01 | `income_vnd_month` | Ánh xạ phân vị: rank của `AMT_INCOME_TOTAL` (train+test gộp) → phân vị của phân phối log-normal thu nhập người lao động VN. Hiệu chỉnh tham số log-normal sao cho trung bình = `borrower_income_mean_vnd` và tỷ số P90/P10 ≈ q5/q1 của GSO. Giữ nguyên thứ hạng (Spearman ≥ 0.98). | AMT_INCOME_TOTAL | borrower_income_mean_vnd, gso_income_pc_2025_q1, gso_income_pc_2025_q5 |
| R-VN-02 | `region_code` | Gán 6 vùng theo `region_population_shares`, có điều kiện: `REGION_RATING_CLIENT` = 1 ưu tiên vùng thu nhập cao (DNB, DBSH), = 3 ưu tiên vùng thu nhập thấp (TDMNPB, TN, DBSCL). Dùng thuật toán gán có ràng buộc biên để tỷ trọng tổng khớp anchor (sai lệch ≤ 3 điểm %). | REGION_RATING_CLIENT | region_population_shares, region_income_pc_2025 |
| R-VN-03 | `urban_flag` | Trong từng vùng, xếp hạng theo `REGION_POPULATION_RELATIVE` (bằng nhau thì phá hòa ngẫu nhiên có seed), nhóm trên cùng đúng bằng tỷ lệ dân thành thị nhận 1. | REGION_POPULATION_RELATIVE | urban_population_share_2024 |

## 2. Lớp tài sản bảo đảm (R-COL) — `syn_collateral`

| Rule | Cột | Quy tắc | Cột thật làm điều kiện | Neo |
|---|---|---|---|---|
| R-COL-01 | `collateral_type` | `FLAG_OWN_CAR='N'` → `motorbike`. `FLAG_OWN_CAR='Y'` → `car` với xác suất p, ngược lại `motorbike`. | FLAG_OWN_CAR | p_car_collateral_given_owner |
| R-COL-02 | `vehicle_age_years` | Ô tô: = `OWN_CAR_AGE` thật (nếu null thì lấy mẫu từ phân phối OWN_CAR_AGE thật của nhóm cùng phân vị thu nhập). Xe máy: lấy mẫu từ phân phối OWN_CAR_AGE thật (cùng thập phân vị thu nhập) cắt ở [0, `gen_motorbike_age_cap`] (giả định tuổi xe máy có hình dạng giống tuổi ô tô; ghi rõ ASSUMPTION). | OWN_CAR_AGE, AMT_INCOME_TOTAL | (phân phối thật) |
| R-COL-03 | `vehicle_segment` | Theo phân vị `income_vnd_month`: xe máy economy/mid/premium; ô tô A/B/C_SUV. Ngưỡng phân vị: `gen_motorbike_segment_cuts`, `gen_car_segment_cuts`. Thêm nhiễu: `gen_segment_noise_share` hồ sơ lệch sang phân khúc kề. | income_vnd_month (← AMT_INCOME_TOTAL) | motorbike_new_price_segments, car_new_price_segments |
| R-COL-04 | `new_price_vnd` | Giá niêm yết của phân khúc × hệ số nhiễu U(0.9, 1.1). | vehicle_segment | motorbike_new_price_segments, car_new_price_segments |
| R-COL-05 | `market_value_vnd` | `new_price_vnd × max((1 − d)^vehicle_age_years × condition, sàn)`, condition ~ U(`gen_condition_min`, 1.0); d theo loại xe; sàn = `gen_residual_value_floor`. | vehicle_age_years | motorbike_depreciation_annual, car_depreciation_annual |

## 3. Lớp khoản vay (R-LOAN) — `syn_loan`

| Rule | Cột | Quy tắc | Cột thật làm điều kiện | Neo |
|---|---|---|---|---|
| R-LOAN-01 | `principal_vnd` | `principal = min(ltv_mục_tiêu × market_value_vnd, f88_max_loan_vnd)`. Với cầm cố, hạn mức bị chặn bởi giá trị xe nên số tiền vay đi theo giá trị tài sản, còn **mức độ vay sát hạn mức** đi theo áp lực nợ thật của khách. | (qua R-LOAN-02) | f88_max_ltv, f88_max_loan_vnd |
| R-LOAN-02 | `ltv` | `ltv_mục_tiêu = f88_max_ltv × g(rank_pct(AMT_CREDIT / AMT_INCOME_TOTAL))`, g tăng tuyến tính từ g_min tới 1, nhiễu `gen_ltv_noise`, chặn trên 1; g_min = 2 × f88_avg_ltv / f88_max_ltv − 1 để LTV trung bình khớp `f88_avg_ltv`. Cột `ltv` lưu = `principal_vnd / market_value_vnd` sau khi áp trần 2 tỷ. Spearman(ltv, AMT_CREDIT/AMT_INCOME_TOTAL) ≥ 0.85. | AMT_CREDIT, AMT_INCOME_TOTAL | f88_max_ltv, f88_avg_ltv |
| R-LOAN-03 | `term_months` | `round(AMT_CREDIT / AMT_ANNUITY)` (số kỳ thật của khoản vay Home Credit), kẹp vào [f88_term_min_months, f88_term_max_months]. AMT_ANNUITY null → trung vị nhóm. | AMT_CREDIT, AMT_ANNUITY | f88_term_min_months, f88_term_max_months |
| R-LOAN-04 | `apr_effective` | Lãi suất thực tế/năm (gồm phí): neo tại `f88_effective_rate_example`, dao động theo loại xe (ô tô thấp hơn) và kỳ hạn; khoảng dao động: `gen_apr_car_factor`, `gen_apr_term_slope`, `gen_apr_noise`. | collateral_type, term_months | f88_effective_rate_example |

## 4. Lớp kết cục (R-OUT) — `syn_outcome` (chỉ train, được đọc TARGET)

| Rule | Cột | Quy tắc | Cột thật làm điều kiện | Neo |
|---|---|---|---|---|
| R-OUT-01 | `max_dpd` | TARGET=0: phần lớn = 0, một phần nhỏ 1–29 (trễ nhẹ), khớp tỷ lệ đúng hạn `f88_ontime_rate_9m2026` ở mức danh mục nếu khả thi. TARGET=1: ≥ 30. | TARGET | f88_ontime_rate_9m2026 |
| R-OUT-02 | `reached_dpd30` | = 1 ⇔ max_dpd ≥ 30 (⇔ TARGET=1). | TARGET | |
| R-OUT-03 | `reached_dpd90` | Trong nhóm TARGET=1: xác suất lên 90+ phụ thuộc loại xe, sao cho tỷ lệ tổn thất ô tô / xe máy xấp xỉ 0.5% / 1.9% (tỷ lệ xóa nợ ròng). Tỷ lệ 90+ trong nhóm xấu nằm trong [0.15, 0.60]. Được dùng thêm cột thật (vd EXT_SOURCE) để phân bổ ai lên 90+, ghi rõ. | TARGET, collateral_type | f88_net_writeoff_monthly_car, f88_net_writeoff_monthly_motorbike, f88_npl_share_dpd31_90, f88_writeoff_dpd |
| R-OUT-04 | `ead_vnd` | Dư nợ tại thời điểm vỡ nợ = principal × phần gốc còn lại theo kỳ trả (giả định trả đều, vỡ nợ ở kỳ ngẫu nhiên trong 1/3 đầu kỳ hạn). Với khoản không lên 90+: = dư nợ tại max_dpd (thông tin), không dùng cho EL. | principal_vnd, term_months | |
| R-OUT-05 | `recovery_vnd` | Nếu reached_dpd90: thu được xe với xác suất `repossession_success_rate`. Thu được: giá bán = market_value × (1 − khấu hao)^(tháng/12) × (1 − mức ép giá), trong đó số tháng thu hồi theo gamma quanh `recovery_months_mean`, mức ép giá = `liquidation_haircut` + `gen_haircut_age_slope` × (tuổi xe − `gen_haircut_reference_age`) + nhiễu `gen_haircut_dispersion`; trừ `recovery_cost_ratio` và chi phí cố định theo loại xe, chiết khấu theo `strategy_funding_cost_annual`, recovery = min(EAD, số còn lại). Không thu được: `recovery_unsecured_rate` × EAD. Không lên 90+: 0. | market_value_vnd, vehicle_age_years, collateral_type | repossession_success_rate, liquidation_haircut, motorbike_depreciation_annual, car_depreciation_annual, recovery_months_mean, recovery_cost_ratio, recovery_cost_fixed_motorbike_vnd, recovery_cost_fixed_car_vnd, recovery_unsecured_rate |
| R-OUT-06 | `lgd` | reached_dpd90: (EAD − recovery) / EAD; ngược lại 0. Trong [0, 1]. | | |

## 5. Kiểm định bắt buộc của lớp sinh (trình bày trong reports/synthetic_validation.md và reports/outcome_validation.md)

- Phủ khóa 100%, không trùng.
- Thứ hạng: Spearman(income_vnd_month, AMT_INCOME_TOTAL) ≥ 0.98; Spearman(ltv, AMT_CREDIT/AMT_INCOME_TOTAL) ≥ 0.85.
- Neo: |mean(income_vnd_month) / borrower_income_mean_vnd − 1| ≤ 15%; tỷ trọng vùng lệch ≤ 3 điểm %.
- Ràng buộc logic: ô tô ⇒ FLAG_OWN_CAR='Y'; tuổi ô tô = OWN_CAR_AGE (khi có); principal ≤ LTV tối đa × giá trị xe và ≤ 2 tỷ; kỳ hạn trong [1, 36].
- Kết cục: TARGET ⇔ reached_dpd30; reached_dpd90 ⇒ TARGET=1; 0 ≤ recovery ≤ EAD; tổn thất trung bình ô tô < xe máy.
- Tái lập: chạy lại cùng seed cho file giống hệt (có unit test kiểm).
