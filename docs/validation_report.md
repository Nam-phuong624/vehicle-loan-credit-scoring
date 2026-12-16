# Báo cáo kiểm định

Người lập cũng là người xây mô hình, nên đây là tự kiểm định, chưa phải kiểm định độc lập.

## Phạm vi

- Mô hình PD LightGBM đã hiệu chỉnh Platt, scorecard đối chứng, ngưỡng duyệt đề xuất và lý do bất lợi.
- Không gồm: hệ thống triển khai, dữ liệu thật của F88, mô hình LGD/EAD ước lượng từ dữ liệu (LGD là công thức trên giả định).

## Kiểm định dữ liệu

| Kiểm tra | Kết quả | Nguồn |
|---|---|---|
| Số dòng 8 bảng so với file gốc | khớp | `data/manifest.json` |
| Giá trị bất thường (`DAYS_EMPLOYED = 365243`: 55,374 dòng) | đổi thành thiếu, thêm cờ | `reports/data_quality.md` |
| Lớp mô phỏng phủ đủ khóa 356,255 hồ sơ | đạt | `reports/synthetic_validation.md` |
| Thu nhập mô phỏng giữ thứ hạng thu nhập thật (Spearman) | 1.000 | `reports/metrics/synthetic_application.json` |
| Lệch giữa `TARGET = 1` và quá hạn từ 30 ngày | 0 dòng | `reports/outcome_validation.md` |
| Cột kết cục lọt vào biến đầu vào | không | `docs/feature_dictionary.csv` |
| Chạy lại toàn bộ hai lần liên tiếp | đầu ra giống hệt | `reports/metrics/reproducibility.json` |

Các kiểm tra trên xác nhận dữ liệu mô phỏng nhất quán với quy tắc đặt ra, **không** xác nhận nó giống thực tế.

## Kiểm định mô hình

- **Phân biệt:** AUC holdout 0.7929 (LightGBM), 0.7607 (scorecard); AUC 5 fold trung bình 0.7908, độ lệch chuẩn 0.0051;
  AUC valid 0.7912 gần với holdout.
- **Hiệu chỉnh:** ECE 0.0035. Theo 10 nhóm PD, nhóm thấp nhất bị dự báo cao hơn thực tế (0.99% so với 0.83%), nhóm cao
  nhất hơi thấp (30.79% so với 31.39%).
- **Rò rỉ:** biến chỉ lấy thông tin có trước ngày nộp đơn; chọn biến và binning chỉ trên train; dự đoán trên train là
  out-of-fold; thêm biến mô phỏng không làm AUC đổi quá 0.005.
- **Đơn giản so với phức tạp:** GRU không đem thêm AUC nên bị bỏ. LightGBM hơn scorecard khoảng 3 điểm AUC, duyệt 80.9% thay vì 74.4% ở cùng nợ xấu 4.28%, đổi lại
  khó giải thích hơn.
- **Công bằng:** tỷ lệ duyệt theo tuổi lệch rõ (tỷ số 0.77), theo giới tính 0.91. Chi tiết ở `docs/model_card.md`.

- **Phụ thuộc điểm ngoài:** bỏ 8 biến `EXT_SOURCE`, AUC từ 0.7929 còn 0.7727 (`reports/ablation_external_score.md`).
- **Tổn thất:** LGD thay đổi theo giá xe, tuổi xe, thời gian và chi phí thu hồi. Tổn thất mỗi năm của lớp mô phỏng
  (0.42%) không tái lập được mức dự phòng F88 (17.0%) kể cả khi tăng tỷ lệ xấu (`docs/strategy_memo.md`).

## Độ ổn định

- PSI điểm: train so với valid 0.0009, holdout 0.0010, application_test 0.0066.
- CSI: 19 trong 20 biến mạnh nhất dưới 0.1. `app_credit_annuity_ratio` đạt 1.46; tính riêng trên vay tiền mặt vẫn 1.40,
  nên không giải thích được bằng cơ cấu sản phẩm.
- Không đo được độ ổn định theo thời gian.

## Kết luận

| Hạng mục | Đánh giá |
|---|---|
| Phương pháp, tái lập, chống rò rỉ | chấp nhận được cho mục đích trình diễn phương pháp |
| Phân biệt và hiệu chỉnh trên tập cùng phân phối | đạt |
| Độ ổn định | điểm ổn định; một biến đầu vào phải theo dõi |
| Dùng cho quyết định thật | **chưa đạt** |

Điều kiện trước khi dùng thật: kiểm định out-of-time trên hồ sơ cầm cố thật; thay dữ liệu thu hồi, chi phí và tổn thất
bằng số thật; rà công bằng và pháp lý đối với biến tuổi và các biến nhân khẩu; tìm nguồn thay cho điểm ngoài (bỏ đi thì AUC còn 0.7727) và thử bản không
dùng `app_credit_annuity_ratio`; kiểm định bởi người độc lập.
