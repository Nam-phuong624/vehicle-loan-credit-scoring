# Giám sát độ ổn định

Sinh bởi `python -m f88cs.monitoring.stability`; số liệu ở `reports/metrics/stability.json`.

## Hiện trạng (chuẩn = train)

| So sánh | PSI điểm cuối | Đánh giá |
|---|---:|---|
| train và application_test | 0.0068 | ổn định |
| train và valid | 0.0009 | ổn định |
| train và holdout | 0.0010 | ổn định |

application_test là tập hồ sơ riêng nhưng không có ngày nộp đơn, nên đây **không phải** đo trôi theo thời gian.

## CSI của 20 biến quan trọng nhất (train và application_test)

| Biến | CSI | Đánh giá |
|---|---:|---|
| app_credit_annuity_ratio | 1.4552 | cảnh báo |
| EXT_SOURCE_1 | 0.0839 | ổn định |
| app_credit_goods_ratio | 0.0825 | ổn định |
| ins_paid_sum | 0.0508 | ổn định |
| prev_amt_annuity_mean | 0.0447 | ổn định |
| prev_application_credit_ratio | 0.0420 | ổn định |
| prev_cnt_payment_mean | 0.0351 | ổn định |
| AMT_ANNUITY | 0.0333 | ổn định |
| app_ext_source_min | 0.0152 | ổn định |
| pos_remaining_instalments | 0.0144 | ổn định |
| app_ext_source_mean | 0.0109 | ổn định |
| EXT_SOURCE_3 | 0.0077 | ổn định |
| DAYS_EMPLOYED | 0.0076 | ổn định |
| ORGANIZATION_TYPE | 0.0057 | ổn định |
| OWN_CAR_AGE | 0.0053 | ổn định |
| bureau_debt_ratio | 0.0047 | ổn định |
| app_ext_source_max | 0.0044 | ổn định |
| NAME_FAMILY_STATUS | 0.0029 | ổn định |
| OCCUPATION_TYPE | 0.0021 | ổn định |
| NAME_EDUCATION_TYPE | 0.0018 | ổn định |

## Biến vượt ngưỡng cảnh báo

- `app_credit_annuity_ratio`: CSI 1.46, tính riêng trên vay tiền mặt còn 1.40. Vay quay vòng chiếm 9.5% ở train và 0.9% ở application_test. Trung vị trên vay tiền mặt: 20.7 (train), 16.2 (application_test).

Cơ cấu sản phẩm không giải thích được phần lớn độ lệch nếu CSI trên vay tiền mặt vẫn cao. Tỷ số khoản vay trên kỳ trả
phản ánh kỳ hạn và lãi suất của gói vay, nên nhiều khả năng hai tệp được chào các gói khác nhau (dữ liệu không có ngày nộp
đơn để khẳng định). Trước khi dùng mô hình cho tệp hồ sơ mới: rà bảng giá sản phẩm, và thử huấn luyện lại không dùng biến
này để xem mô hình phụ thuộc vào nó bao nhiêu. PSI điểm cuối vẫn ở mức ổn định.

## Ngưỡng cảnh báo đề xuất

| Chỉ số | Theo dõi | Hành động |
|---|---|---|
| PSI điểm | từ 0.1 | từ 0.25: dừng nới ngưỡng, rà nguyên nhân, cân nhắc hiệu chỉnh lại |
| CSI từng biến | từ 0.1 | từ 0.25: kiểm nguồn dữ liệu trước, rồi mới xét mô hình |
| Tỷ lệ duyệt | lệch 5 điểm % so với kế hoạch | lệch 10 điểm % |
| FPD30 của giải ngân mới | cao hơn dự báo 20% | cao hơn dự báo 40% |

Ngưỡng PSI/CSI là quy ước phổ biến trong ngành; ngưỡng tỷ lệ duyệt và FPD30 là đề xuất của dự án.

## Quy trình hằng tháng

1. **Ngày 5:** chạy PSI điểm và CSI trên hồ sơ nộp trong tháng trước, so với tập phát triển.
2. **Ngày 10:** đối chiếu tỷ lệ duyệt, tỷ lệ cầm ô tô/xe máy, phân phối điểm theo vùng và phòng giao dịch.
3. **Khi đủ tuổi nợ:** FPD30 theo lô giải ngân; 90+ và thu hồi theo lô sau 6 tháng.
4. **Hằng quý:** AUC/KS và bảng hiệu chỉnh PD trên lô đã đủ tuổi; so với mô hình đối chứng (scorecard).
5. **Kích hoạt huấn luyện lại** khi PSI từ 0.25, hoặc AUC giảm quá 0.03, hoặc tỷ lệ xấu thực tế lệch PD trung bình quá 20%
   trong 2 kỳ liên tiếp.
6. Ghi biên bản: chỉ số, người xem, quyết định.
