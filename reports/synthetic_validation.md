# Kiểm định lớp dữ liệu mô phỏng lúc nộp đơn (SIMULATED)

Sinh bởi `python -m f88cs.synth.application.generate`; số liệu ở `reports/metrics/synthetic_application.json`.
Quy tắc: `docs/synthetic_rules.md`.

## Phủ khóa và thứ hạng

- Số hồ sơ: 356,255 (train + test), khóa khớp và không trùng: đạt.
- Spearman(thu nhập VND, AMT_INCOME_TOTAL) = 1.0000.
- Spearman(LTV, AMT_CREDIT / AMT_INCOME_TOTAL) = 0.9958.

## Khớp số liệu neo

- Thu nhập trung bình 9.99 triệu/tháng (neo 10.00); P90/P10 = 5.55.
- Tỷ lệ thành thị 0.382.
- LTV trung bình 0.528 (neo F88 0.528).

| Vùng | Tỷ trọng neo | Tỷ trọng sinh | REGION_RATING_CLIENT trung bình |
|---|---:|---:|---:|
| DBSH | 0.2368 | 0.2368 | 1.809 |
| TDMNPB | 0.1315 | 0.1315 | 2.418 |
| BTB_DHMT | 0.2070 | 0.2070 | 2.177 |
| TN | 0.0616 | 0.0616 | 2.387 |
| DNB | 0.1897 | 0.1897 | 1.756 |
| DBSCL | 0.1734 | 0.1734 | 2.153 |

## Ràng buộc logic (số dòng vi phạm)

- Cầm ô tô nhưng không có ô tô thật: 0.
- Tuổi ô tô khác OWN_CAR_AGE: 0.
- Vượt LTV tối đa: 0; vượt hạn mức sản phẩm: 0.

## Cơ cấu khoản vay

- Tỷ lệ cầm ô tô 0.119 (trong nhóm có ô tô 0.349).
- Kỳ hạn trung vị 20 tháng. Lãi suất thực tế trung bình: xe máy 1.346, ô tô 0.874.

| Phân khúc | Số tiền vay trung vị (triệu VND) |
|---|---:|
| A | 49.4 |
| B | 80.6 |
| C_SUV | 145.6 |
| economy | 2.8 |
| mid | 7.0 |
| premium | 14.9 |

Đối chiếu hạn mức tham khảo công bố cho xe máy: xe_so: 3-10 triệu; xe_ga_pho_thong: 8-20 triệu; xe_ga_cao_cap: 20-55 triệu.

Trung vị sinh ra cho xe máy thấp hơn các khoảng này. Nguyên nhân nhiều khả năng là giả định tuổi xe máy có hình
dạng giống tuổi ô tô (trung vị 9 năm) cộng khấu hao mỗi năm. Tham số được giữ nguyên, không chỉnh cho khớp;
số tiền vay, tổn thất và doanh thu xe máy vì vậy có thể thấp hơn thực tế.

## Điều không nên suy ra

- Các biến này là hàm của cột thật cộng nhiễu, không mang thông tin mới về khả năng trả nợ.
- Không được kết luận LTV hay loại xe dự báo vỡ nợ từ bộ dữ liệu này.
