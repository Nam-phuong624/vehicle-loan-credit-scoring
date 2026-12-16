# Model card: xác suất vỡ nợ cho khoản vay cầm cố đăng ký xe

Dự án cá nhân, chưa chạy với khách hàng thật. Số liệu lấy từ `reports/metrics/*.json` và `config/anchors.yaml`.

## Mục đích

- **Dùng để:** ước lượng PD của một hồ sơ vay mới, đổi thành điểm, gợi ý ngưỡng duyệt và đưa lý do bất lợi cho nhân
  viên phòng giao dịch.
- **Không dùng để:** ra quyết định tự động với khách thật, định giá lãi suất, hay kết luận về danh mục của F88. Khi
  chưa kiểm định lại trên hồ sơ cầm cố thật thì mô hình chỉ là khung phương pháp.
- **Người đọc:** người duyệt chính sách tín dụng, người kiểm định mô hình, người vận hành.

## Dữ liệu

| Phần | Nguồn | Ghi chú |
|---|---|---|
| Hồ sơ, lịch sử tín dụng, nhãn | Home Credit Default Risk (Kaggle) | dữ liệu thật, không phải khách Việt Nam |
| Thu nhập VND, vùng, xe, khoản vay | quy tắc trong `docs/synthetic_rules.md` | **SIMULATED** |
| Ngày quá hạn, thu hồi, LGD | quy tắc, nhất quán với nhãn thật | **SIMULATED** |

- **Nhãn:** `TARGET = 1` là khách gặp khó khăn trả nợ. Home Credit không công bố số ngày trễ và số kỳ quan sát;
  dự án **giả định** đó là trễ từ 30 ngày.
- **Tập:** train 199,881, valid 46,127, holdout 61,503 hồ sơ có nhãn, thêm 48,744 hồ sơ không nhãn. Tỷ lệ xấu
  khoảng 0.0807.
- Home Credit không có ngày nộp đơn nên không chia theo thời gian (`reports/validation_design.md`).

## Mô hình

- **Mô hình chính:** LightGBM, trung bình 5 fold, 261 biến thật từ hồ sơ và 6 bảng lịch sử; hiệu chỉnh Platt trên
  valid. Điểm theo thang 600 tại odds tốt:xấu 50:1, PDO 20.
- **Mô hình đối chứng:** scorecard WoE và hồi quy logistic, 25 biến.
- **Đã thử và bỏ:** GRU trên chuỗi trả góp. Blend với GRU không hơn LightGBM tới mức 0.003 đã đặt trước
  (`reports/sequence_model.md`).
- **Không đưa vào:** giới tính; mọi biến mô phỏng (thêm vào không làm AUC đổi quá 0.005); mọi cột kết cục.
- **Giải thích:** đóng góp TreeSHAP gom theo nhóm nghiệp vụ, lấy 3 nhóm đẩy rủi ro lên nhiều nhất
  (`docs/reason_code_catalog.csv`). Lý do có đóng góp không dương thì không phải lý do bất lợi và không nên hiển thị.

## Hiệu năng

Trên holdout:

| Chỉ số | LightGBM | Scorecard |
|---|---:|---:|
| AUC | 0.7929 | 0.7607 |
| Gini | 0.5858 | 0.5213 |
| KS | 0.4470 | 0.3963 |

- Cross-validation LightGBM: AUC 0.7908, độ lệch chuẩn 0.0051.
- Hiệu chỉnh: ECE 0.0035, Brier 0.0651; PD trung bình 0.0797 so với tỷ lệ xấu quan sát 0.0807.
- GRU một mình đạt AUC 0.6428; blend đạt 0.7928.

**Ngưỡng đề xuất 544 điểm** (trần nợ xấu 5%, lợi nhuận **SIMULATED**): duyệt 80.9%, nợ xấu trong nhóm duyệt 4.28%.
Nếu tệp khách rủi ro hơn thì ngưỡng cho lợi nhuận cao nhất chặt dần, tới 561 điểm ở tỷ lệ xấu 35%. Xem
`docs/strategy_memo.md`.

- Ở cùng nợ xấu 4.28%, LightGBM duyệt 80.9% còn scorecard duyệt 74.4%. Khi cùng duyệt một số hồ sơ, nhóm chỉ LightGBM
  nhận có nợ xấu 9.11%, nhóm chỉ scorecard nhận 18.52%.
- Không có `EXT_SOURCE`: AUC 0.7727, duyệt 77.1% ở nợ xấu 4.28% (`reports/ablation_external_score.md`).

### So giữa các nhóm khách (holdout, ngưỡng 544)

| Nhóm | Tỷ lệ xấu quan sát | PD trung bình | Tỷ lệ duyệt | Khách tốt bị từ chối | AUC |
|---|---:|---:|---:|---:|---:|
| Nữ | 6.99% | 7.31% | 83.5% | 13.7% | 0.788 |
| Nam | 10.17% | 9.27% | 76.0% | 19.8% | 0.791 |
| Dưới 30 tuổi | 11.30% | 11.46% | 67.3% | 28.1% | 0.767 |
| 30 đến 44 tuổi | 8.83% | 8.75% | 78.2% | 18.0% | 0.799 |
| Từ 45 tuổi | 6.37% | 6.17% | 87.7% | 10.0% | 0.782 |

Tỷ lệ duyệt thấp nhất chia cao nhất: 0.91 theo giới tính, 0.77 theo tuổi (`reports/metrics/fairness.json`).

## Hạn chế

- **Khác tệp khách:** người vay Home Credit không phải khách cầm cố đăng ký xe ở Việt Nam. Các con số hiệu năng không
  chuyển thẳng sang được.
- **Không có out-of-time:** hiệu năng nhiều khả năng lạc quan hơn khi dùng theo thời gian.
- **Phụ thuộc điểm ngoài:** `EXT_SOURCE` là nhóm biến mạnh nhất, không rõ nguồn gốc và đơn vị thật khó có đúng như vậy.
- **Công bằng:** tuổi, học vấn, tình trạng gia đình và khu vực đang là biến đầu vào, và khoảng cách tỷ lệ duyệt theo
  tuổi là đáng kể. Cần rà pháp lý và chính sách trước khi dùng; giới tính tuy bị loại vẫn có thể lọt qua biến khác.
  Nam được dự báo PD thấp hơn tỷ lệ xấu thật.
- **Kinh tế khoản vay:** tổn thất mô phỏng khoảng 0.42% dư nợ mỗi năm, thấp hơn rất nhiều so với mức 17.0% suy từ chi
  phí dự phòng F88. Lợi nhuận tuyệt đối không dùng được; chỉ nên đọc chiều và độ nhạy.
- **Nhãn:** định nghĩa 30 ngày là giả định, không phải 90 ngày theo chuẩn thường dùng cho PD.
- **LGD:** công thức trên giả định (giá và tuổi xe, khấu hao, thời gian và chi phí thu hồi), chưa ước lượng từ dữ liệu
  thu hồi thật. Với xe máy, LGD khi 90+ tăng từ 43.7% (LTV dưới 45%) lên 57.3% (LTV từ 65%).
- **Chưa làm:** reject inference, chấm điểm hành vi theo tháng.

## Giám sát

- Hằng tháng: PSI điểm và CSI của 20 biến mạnh nhất; theo dõi từ 0.1, hành động từ 0.25.
- Hiện trạng: PSI điểm train so với application_test 0.0066. Biến `app_credit_annuity_ratio` có CSI 1.46, cần rà bảng
  giá sản phẩm và thử huấn luyện lại không có biến này.
- Khi đủ tuổi nợ: FPD30, 90+, thu hồi theo lô; hằng quý xem lại AUC, KS, hiệu chỉnh.
- Quy trình và điều kiện huấn luyện lại: `reports/monitoring.md`.
