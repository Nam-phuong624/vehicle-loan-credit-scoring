# Nhật ký kiểm tra bảng neo số liệu

Ngày kiểm: 2026-12-16. Quy ước: chỉ ghi "đã có nguồn" khi trang được mở và đọc thấy con số.
Không đọc được thì chuyển thành giả định có khoảng low/high.

## Trang đã mở và khớp

| Anchor | Cách kiểm |
|---|---|
| gso_income_pc_2025_national, _urban, _rural | Mở bài znews: 6 / 7,4 / 5,2 triệu |
| gso_income_growth_2025 | Cùng bài znews: tăng 10,9% so với 2024 |
| gso_income_pc_2025_q1, _q5, _southeast, _northern_midlands | Mở bài daibieunhandan: 2,1 / 11,8 / gần 7,5 / gần 4,2 triệu |
| f88_term_min_months, f88_term_max_months, f88_max_loan_vnd | Mở bài 24hmoney: "thường có kỳ hạn 1-36 tháng", tối đa 2 tỷ. Trang ô tô trên f88.vn ghi kỳ hạn 3-18 tháng, hẹp hơn |
| f88_npl_ratio_2025, f88_npl_share_dpd31_90 | Mở bài vnbusiness: "khoảng 7,83%", nhóm 31-90 ngày hơn 60% |
| f88_writeoff_dpd | Mở bài tapchitoaan: quá hạn trên 90 ngày được xóa khỏi nội bảng, vẫn theo dõi thu hồi |
| f88_fpd30_9m2026, f88_ontime_rate_9m2026, f88_net_writeoff_monthly_car, _motorbike | Mở bài 24hmoney (16/10/2026): 2,9%, 83,3%, 0,5%, 1,9% |
| f88_avg_ltv (mới) | Cùng bài: LTV bình quân 52,8% |
| f88_motorbike_loan_reference_vnd (mới) | Mở trang f88.vn về vay bằng cavet xe máy, chép bảng hạn mức tham khảo |
| hc_train_rows, hc_target_rate | Trang Kaggle chỉ render bằng JavaScript; hai số được đếm lại trên file tải về |

## Bốn mục ban đầu chưa có nguồn

- **region_population_shares**: không mở được nso.gov.vn. Lấy dân số 6 vùng ngày 1/4/2024 từ danso.info (trang thứ cấp
  chép kết quả điều tra giữa kỳ), lưu thành `region_population_2024`, rồi tính tỷ trọng (DERIVED). Tổng 6 vùng lệch
  1 người so với tổng cả nước do làm tròn của nguồn. Dùng phân chia 6 vùng trước 2025.
- **region_income_pc_2025**: báo chí chỉ nêu số 2025 của Đông Nam Bộ và Trung du miền núi phía Bắc. Bốn vùng còn lại
  = số 2024 (taichinhdoanhnghiep.net.vn, `region_income_pc_2024`) nhân mức tăng cả nước 10,9% (DERIVED).
  Đối chiếu: cách này cho Trung du miền núi phía Bắc 4,21 triệu (thực tế gần 4,2) nhưng cho Đông Nam Bộ 7,87 triệu
  (thực tế gần 7,5), nên sai số vùng có thể tới khoảng 5%. Số này chỉ dùng để xếp thứ tự vùng.
- **motorbike_new_price_segments**: bảng giá bán lẻ đề xuất Honda 11/2026 đăng trên cafef. Mở thêm bảng 9/2026 của
  vtcnews để đối chiếu (Wave Alpha trùng khớp; vtcnews không nêu bản Air Blade 125 tiêu chuẩn và SH 125i).
- **car_new_price_segments**: Kia Morning (oto.com.vn), Toyota Vios (bonbanh.com), Mazda CX-5 (baolamdong.vn). Đây là
  trang tổng hợp và báo địa phương nên ghi SOURCED_SECONDARY.

## Chuyển thành giả định

| Anchor | Lý do |
|---|---|
| gso_household_size_2025, gso_working_age_per_household_2025 | Thông cáo NSO (https) không mở lại được từ máy này |
| f88_effective_rate_example | Bài Lao Động tải về rỗng; chưa đọc được con số trong bài gốc |
| f88_max_ltv | Nguồn blog nói chung, không riêng F88; f88.vn không công bố. LTV bình quân 52,8% đã có nguồn |

## Giả định giữ nguyên, chưa tìm được nguồn

- motorbike_depreciation_annual, car_depreciation_annual: trang thư viện pháp luật có bảng chất lượng còn lại trả về
  lỗi 403 nên chưa đối chiếu được.
- p_car_collateral_given_owner, repossession_success_rate, liquidation_haircut: không thấy số công bố.

## Giả định cho chiến lược ngưỡng duyệt

- strategy_funding_cost_annual, strategy_origination_cost_vnd, strategy_max_bad_rate, strategy_interest_realisation là
  giả định của dự án. Mỗi tham số có khoảng low/high và được chạy độ nhạy.
- strategy_opex_annual_ratio được suy từ lãi trước thuế, chi phí dự phòng, CIR quý 4 và dư nợ gốc F88 2025 (bốn bài báo
  đã mở và đọc ngày 2026-12-16, ghi trong anchors.yaml). Số của báo chí dẫn lại, chưa đối chiếu báo cáo tài chính.
- Bản đầu giả định vận hành 45%/năm và thực thu 60%: khi đó mọi ngưỡng đều lỗ, trái với việc F88 công bố lãi trước thuế
  907 tỷ, nên đã ước lượng lại. Hai giá trị cũ vẫn nằm trong khoảng độ nhạy.
- Dư nợ F88 cuối 2025 có hai con số khác nhau giữa các báo (7.216 tỷ dư nợ gốc và khoảng 5.631,6 tỷ); dùng dư nợ gốc.
