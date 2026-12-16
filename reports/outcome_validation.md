# Kiểm định lớp kết cục mô phỏng (SIMULATED)

Sinh bởi `python -m f88cs.synth.outcome.generate`; số liệu ở `reports/metrics/synthetic_outcome.json`.

## Nhất quán với nhãn thật

- Số khoản: 307,511 (chỉ tập train).
- Số dòng lệch giữa TARGET = 1 và max_dpd >= 30: 0.
- Tỷ lệ 90+ trong nhóm xấu: 0.350.
- Tỷ lệ không trễ ngày nào: 0.833 (neo F88 0.833).
- Số khoản thu hồi vượt dư nợ: 0.

## Tổn thất theo loại tài sản

| Loại | Tỷ lệ xấu (thật) | Tỷ lệ 90+ trong xấu | LGD TB khi 90+ | Tỷ lệ tổn thất (90+ x LGD) | Tổn thất ròng / gốc |
|---|---:|---:|---:|---:|---:|
| motorbike | 0.0818 | 0.3786 | 0.3976 | 0.0123 | 0.0097 |
| car | 0.0728 | 0.1121 | 0.4060 | 0.0033 | 0.0022 |

Tổn thất ô tô / xe máy = 0.269 (tỷ số xóa nợ ròng tháng F88 công bố: 0.263).

## Giới hạn

- Chênh lệch tổn thất giữa hai loại xe là kết quả được dựng ra để khớp neo, không phải phát hiện từ dữ liệu.
- Chỉ khớp tỷ số giữa hai loại xe, không khớp mức tuyệt đối (neo là tỷ lệ theo tháng trên dư nợ).
- EXT_SOURCE được dùng để chọn khoản nào lên 90+; giá trị xe khi thanh lý lấy bằng giá lúc nộp đơn.
