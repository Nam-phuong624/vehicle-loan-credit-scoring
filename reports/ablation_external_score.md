# Mô hình không dùng điểm đánh giá bên ngoài

Sinh bởi `python -m f88cs.models.ablation`; số liệu ở `reports/metrics/ablation.json`.

Bỏ 8 biến dẫn xuất từ `EXT_SOURCE` (253 biến còn lại), giữ nguyên
tham số, seed và cách chia. Số dưới đây tính trên holdout.

| Chỉ số | Đủ biến | Không có điểm ngoài |
|---|---:|---:|
| AUC | 0.7929 | 0.7727 |
| Gini | 0.5858 | 0.5454 |
| KS | 0.4470 | 0.4073 |
| Tỷ lệ duyệt khi nợ xấu tối đa 3.00% | 64.2% | 57.1% |
| Tỷ lệ duyệt khi nợ xấu tối đa 4.28% | 80.9% | 77.1% |
| Tỷ lệ duyệt khi nợ xấu tối đa 6.00% | 92.8% | 91.4% |

AUC giảm 0.0202. Đây là phần sức mạnh mà đơn vị không có các điểm này sẽ không có được từ cùng dữ liệu; muốn
bù lại phải tìm nguồn thông tin khác.

## Biến đứng đầu khi không có điểm ngoài

| Biến | Trung bình trị tuyệt đối SHAP |
|---|---:|
| app_credit_goods_ratio | 0.115 |
| ORGANIZATION_TYPE | 0.115 |
| bureau_days_credit_mean | 0.108 |
| DAYS_EMPLOYED | 0.107 |
| app_credit_annuity_ratio | 0.102 |
| OCCUPATION_TYPE | 0.100 |
| bureau_debt_ratio | 0.089 |
| AMT_ANNUITY | 0.089 |
| bureau_max_overdue_amount | 0.087 |
| DAYS_LAST_PHONE_CHANGE | 0.082 |

## Giới hạn

- Các biến còn lại vẫn gồm lịch sử tín dụng ở nơi khác và lịch sử vay tại Home Credit, khách vay lần đầu sẽ có ít hơn.
- Không dò lại siêu tham số cho tập biến nhỏ hơn.
