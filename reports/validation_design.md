# Thiết kế kiểm định

Sinh bởi `python -m f88cs.models.split` (seed 42); số liệu ở `reports/metrics/splits.json`.

| Tập | Số hồ sơ | Tỷ lệ xấu |
|---|---:|---:|
| train | 199,881 | 0.0807 |
| valid | 46,127 | 0.0807 |
| holdout | 61,503 | 0.0807 |
| test (application_test, không có nhãn) | 48,744 | - |

## Vai trò từng tập

- **train** (5 fold phân tầng): fit binning, hồi quy, LightGBM, mô hình chuỗi; chọn biến chỉ trên tập này.
- **valid**: dừng sớm, chọn siêu tham số, hiệu chỉnh PD.
- **holdout**: chỉ để báo cáo hiệu năng và mô phỏng chiến lược duyệt. Không dùng để chọn bất cứ thứ gì trước đó.
- **test**: đo độ ổn định phân phối điểm (PSI).

## Vì sao không chia out-of-time

Chuẩn trong chấm điểm tín dụng là kiểm định out-of-time: huấn luyện trên hồ sơ cũ, kiểm trên hồ sơ mới hơn.
Home Credit **không cung cấp ngày nộp đơn**; mọi cột DAYS_* đều tính tương đối so với ngày nộp của chính hồ sơ đó,
nên không xếp được các hồ sơ theo thời gian. SK_ID_CURR cũng không được công bố là tăng theo thời gian.

Thay thế:

1. Holdout ngẫu nhiên phân tầng, giữ kín tới cuối.
2. application_test là một tập hồ sơ riêng do Home Credit cung cấp, dùng đo PSI so với train.
3. Kế hoạch giám sát hằng tháng khi triển khai (`reports/monitoring.md`).

Hệ quả: hiệu năng báo cáo ở đây **không đo được suy giảm theo thời gian** và nhiều khả năng lạc quan hơn thực tế.
