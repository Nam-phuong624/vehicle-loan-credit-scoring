# Memo: ngưỡng duyệt khoản vay cầm cố đăng ký xe

> Sinh bởi `python -m f88cs.strategy.cutoff`; số liệu ở `reports/metrics/strategy.json` và
> `reports/tables/cutoff_table.csv`. Người vay là khách Home Credit, khoản vay và tài sản bảo đảm là **SIMULATED**.
> Đây là khung phân tích, chưa phải bằng chứng về lợi nhuận của một danh mục thật.

## Khuyến nghị

**Duyệt hồ sơ có điểm từ 544 trở lên.** Trên holdout: tỷ lệ duyệt 80.9%, tỷ lệ
nợ xấu trong nhóm được duyệt 4.28%, lợi nhuận kỳ vọng 168.9 tỷ VND.

So sánh:

| Phương án | Ngưỡng | Tỷ lệ duyệt | Nợ xấu | Lợi nhuận kỳ vọng |
|---|---:|---:|---:|---:|
| Đề xuất (nợ xấu <= 5%) | 544 | 80.9% | 4.28% | 168.9 tỷ |
| Lợi nhuận cao nhất, không ràng buộc | 514 | 95.3% | 6.50% | 178.9 tỷ |
| Duyệt tất cả | 450 | 100.0% | 8.07% | 177.1 tỷ |

Điểm quan trọng cho người quyết định: với giả định cơ sở, **trần nợ xấu mới là thứ quyết định ngưỡng**, không phải lợi nhuận. Chênh lệch lợi nhuận giữa hai dòng đầu là cái giá của khẩu vị rủi ro; ban điều hành cần chọn trần này.

**Cảnh báo:** tổn thất mô phỏng chỉ khoảng 0.42% dư nợ mỗi năm, trong khi chi phí dự phòng
F88 2025 tương đương 17.0%. Lợi nhuận ở bảng trên vì vậy **cao hơn thực tế**. Ngưỡng trên chỉ
áp dụng cho tệp khách giống Home Credit; xem mục "Nếu khách rủi ro cao hơn" trước khi dùng cho cho vay cầm cố.

### Theo loại tài sản (ở ngưỡng đề xuất)

| Tài sản | Tỷ lệ duyệt | Nợ xấu | Tổng giải ngân (VND) | Tổn thất / giải ngân | Lợi nhuận / giải ngân |
|---|---:|---:|---:|---:|---:|
| Xe máy | 80.6% | 4.28% | 289.3 tỷ | 0.56% | 30.8% |
| Ô tô | 83.5% | 4.27% | 616.9 tỷ | 0.16% | 13.0% |

Thu hồi: ô tô: lên 90+ 12.3%, LGD khi 90+ 47.5%, LGD gộp 5.8%; xe máy: lên 90+ 38.0%, LGD khi 90+ 49.7%, LGD gộp 18.9%. Ô tô tổn thất thấp hơn chủ yếu vì ít đi tiếp lên 90+, điều này được dựng theo số xóa nợ ròng F88
công bố chứ không phải học từ dữ liệu.

### Tài sản bảo đảm tác động thế nào (holdout, duyệt tất cả)

| Tài sản | LTV | Số hồ sơ | PD | Kỳ hạn TB (tháng) | LGD khi 90+ | Tổn thất/năm trên dư nợ | Lợi nhuận/năm trên dư nợ |
|---|---|---:|---:|---:|---:|---:|---:|
| Xe máy | dưới 45% | 13,876 | 7.6% | 16 | 43.7% | 1.08% | 18.6% |
| Xe máy | 45-55% | 15,755 | 8.7% | 19 | 47.3% | 0.94% | 21.0% |
| Xe máy | 55-65% | 16,149 | 8.4% | 25 | 51.6% | 0.70% | 22.7% |
| Xe máy | từ 65% | 8,432 | 7.1% | 29 | 57.3% | 0.60% | 22.5% |
| Ô tô | dưới 45% | 2,061 | 6.7% | 16 | 40.3% | 0.29% | 10.5% |
| Ô tô | 45-55% | 2,079 | 7.9% | 20 | 42.3% | 0.25% | 9.8% |
| Ô tô | 55-65% | 2,143 | 7.6% | 25 | 45.5% | 0.19% | 9.3% |
| Ô tô | từ 65% | 1,008 | 6.3% | 30 | 50.3% | 0.15% | 9.1% |

LTV cao làm LGD tăng. PD không tăng theo LTV, còn kỳ hạn thì dài ra, nên số tổng cả đời khoản vay dễ gây hiểu nhầm; hai
cột cuối đã quy về một năm.

LGD tính riêng cho từng khoản từ giá xe, tuổi xe, thời gian thu hồi và chi phí (`docs/synthetic_rules.md`, R-OUT-05).
Đây là công thức trên giả định, chưa ước lượng từ dữ liệu thu hồi thật.

### Bảng ngưỡng (holdout)

| Ngưỡng điểm | Tỷ lệ duyệt | Nợ xấu | Tổn thất kỳ vọng | Lợi nhuận kỳ vọng |
|---:|---:|---:|---:|---:|
| 450 | 100.0% | 8.07% | 5.4 tỷ | 177.1 tỷ |
| 500 | 98.0% | 7.23% | 4.8 tỷ | 178.7 tỷ |
| 514 | 95.3% | 6.50% | 4.3 tỷ | 178.9 tỷ |
| 527 | 90.7% | 5.61% | 3.6 tỷ | 177.3 tỷ |
| 536 | 86.1% | 4.96% | 3.1 tỷ | 174.1 tỷ |
| 544 | 80.9% | 4.28% | 2.6 tỷ | 168.9 tỷ |
| 550 | 76.1% | 3.87% | 2.2 tỷ | 162.6 tỷ |
| 556 | 70.8% | 3.39% | 1.9 tỷ | 154.9 tỷ |
| 561 | 66.0% | 3.11% | 1.6 tỷ | 147.5 tỷ |
| 566 | 60.6% | 2.85% | 1.4 tỷ | 138.0 tỷ |
| 570 | 56.1% | 2.58% | 1.2 tỷ | 129.9 tỷ |
| 574 | 51.3% | 2.31% | 1.0 tỷ | 121.0 tỷ |
| 578 | 46.3% | 2.13% | 0.8 tỷ | 110.8 tỷ |
| 582 | 41.4% | 1.97% | 0.7 tỷ | 100.0 tỷ |
| 586 | 36.3% | 1.81% | 0.5 tỷ | 89.1 tỷ |
| 591 | 30.1% | 1.56% | 0.4 tỷ | 75.9 tỷ |
| 595 | 25.4% | 1.35% | 0.3 tỷ | 65.5 tỷ |
| 599 | 20.9% | 1.18% | 0.2 tỷ | 54.5 tỷ |
| 604 | 15.7% | 1.04% | 0.2 tỷ | 41.5 tỷ |
| 610 | 10.5% | 0.82% | 0.1 tỷ | 28.5 tỷ |
| 619 | 5.1% | 0.64% | 0.0 tỷ | 14.4 tỷ |

## Mô hình phức tạp hơn đáng giá bao nhiêu

Tỷ lệ duyệt trên holdout khi giữ cùng mức nợ xấu (tính bằng nhãn thật):

| Nợ xấu tối đa | LightGBM | Scorecard | Chênh |
|---:|---:|---:|---:|
| 3.00% | 64.2% | 53.1% | +11.1 điểm % |
| 4.28% | 80.9% | 74.4% | +6.6 điểm % |
| 6.00% | 92.8% | 90.6% | +2.3 điểm % |

Khi hai mô hình cùng duyệt 49,783 hồ sơ:

| Nhóm | Số hồ sơ | Nợ xấu thật | Lợi nhuận theo kết cục thật (VND) |
|---|---:|---:|---:|
| LightGBM duyệt | 49,783 | 4.28% | 169.3 tỷ |
| Scorecard duyệt | 49,783 | 4.85% | 166.9 tỷ |
| Chỉ LightGBM nhận | 3,040 | 9.11% | 6.0 tỷ |
| Chỉ scorecard nhận | 3,040 | 18.52% | 3.7 tỷ |

Chênh lợi nhuận ở cùng số hồ sơ: 2.4 tỷ VND trên tập holdout (khoản vay mô phỏng). Đây là cái để cân với chi phí
vận hành và giải trình một mô hình khó đọc hơn. Phần nợ xấu là nhãn thật, phần tiền phụ thuộc giả định.

## Nếu khách rủi ro cao hơn

Khách xấu trong dữ liệu được tăng trọng số để tỷ lệ xấu đạt từng mức (giả định mô hình vẫn xếp hạng như cũ, chỉ mức rủi
ro chung đổi). Ngưỡng chọn lại trên valid theo lợi nhuận cao nhất, không áp trần nợ xấu; số dưới đây tính trên holdout.
Lợi nhuận quy về cùng số hồ sơ nộp đơn.

**Ngưỡng lời nhất chặt dần khi tệp khách rủi ro hơn:** 500 điểm ở tỷ lệ xấu 8%, 561 điểm ở
35%. Đơn vị nên đo tỷ lệ xấu thật của mình trước rồi mới chọn ngưỡng.

| Tỷ lệ xấu | Xấu lên 90+ | Tổn thất/năm (duyệt tất cả) | Ngưỡng | Tỷ lệ duyệt | Nợ xấu nhóm duyệt | Lợi nhuận | Giữ ngưỡng đề xuất | Thu hồi bất lợi | LightGBM hơn scorecard |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8% | 35% | 0.4% | 500 | 98.0% | 7.2% | 177.7 tỷ | 169.3 tỷ | 173.3 tỷ | 0.7 tỷ |
| 15% | 35% | 0.8% | 527 | 88.6% | 10.7% | 141.9 tỷ | 140.2 tỷ | 135.8 tỷ | 2.5 tỷ |
| 25% | 35% | 1.4% | 544 | 73.9% | 14.5% | 98.2 tỷ | 98.2 tỷ | 91.1 tỷ | 3.0 tỷ |
| 35% | 35% | 1.9% | 561 | 54.1% | 16.4% | 67.0 tỷ | 56.3 tỷ | 61.0 tỷ | 4.7 tỷ |
| 8% | 60% | 0.7% | 514 | 95.3% | 6.5% | 174.9 tỷ | 167.4 tỷ | 168.2 tỷ | 1.7 tỷ |
| 15% | 60% | 1.4% | 527 | 88.6% | 10.7% | 137.1 tỷ | 136.8 tỷ | 126.7 tỷ | 2.8 tỷ |
| 25% | 60% | 2.3% | 550 | 68.8% | 13.2% | 94.9 tỷ | 92.5 tỷ | 84.6 tỷ | 4.4 tỷ |
| 35% | 60% | 3.3% | 561 | 54.1% | 16.4% | 62.3 tỷ | 48.3 tỷ | 52.0 tỷ | 5.2 tỷ |

- Cột "Thu hồi bất lợi": giữ ngưỡng đã chọn, đẩy mọi tham số thu hồi về phía xấu (bán lâu hơn, chi phí và khấu hao cao
  hơn, khó thu được xe hơn).
- Cột cuối: cùng tỷ lệ duyệt, chênh lợi nhuận giữa hai mô hình.
- Để tổn thất đạt mức dự phòng F88 (17.0% dư nợ mỗi năm), khi 35% khoản xấu lên 90+: không đạt được kể cả khi tỷ lệ xấu tới 90%; khi 60% khoản xấu lên 90+: không đạt được kể cả khi tỷ lệ xấu tới 90%. Phần còn
  thiếu cho thấy lớp kết cục mô phỏng nhẹ hơn danh mục F88, một phần vì dư nợ ở đây dồn vào ô tô là loại ít lên 90+.
- Tỷ lệ 35% là giả định cơ sở, 60% là giả định riêng cho kịch bản.
- Lợi nhuận còn dương ở mọi dòng **không** có nghĩa tệp rủi ro cao là an toàn: tổn thất ở đây vẫn thấp hơn xa mức F88 và
  lãi suất là giả định.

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
| Lãi suất hiệu dụng/năm (gồm phí) | 0.6 | 619 | 5.1% | 0.64% | -11.0 tỷ |
| Lãi suất hiệu dụng/năm (gồm phí) | 1.4 | 544 | 80.9% | 4.28% | 169.7 tỷ |
| Tỷ lệ lãi phí thực thu so với hợp đồng | 0.6 | 619 | 5.1% | 0.64% | -1.2 tỷ |
| Tỷ lệ lãi phí thực thu so với hợp đồng | 0.95 | 544 | 80.9% | 4.28% | 246.6 tỷ |
| Chi phí vốn/năm | 0.1 | 544 | 80.9% | 4.28% | 214.2 tỷ |
| Chi phí vốn/năm | 0.18 | 544 | 80.9% | 4.28% | 123.7 tỷ |
| Chi phí vận hành/năm trên dư nợ | 0.2 | 544 | 80.9% | 4.28% | 248.1 tỷ |
| Chi phí vận hành/năm trên dư nợ | 0.45 | 619 | 5.1% | 0.64% | -1.9 tỷ |
| Chi phí giải ngân mỗi hồ sơ (VND) | 200,000 | 544 | 80.9% | 4.28% | 183.9 tỷ |
| Chi phí giải ngân mỗi hồ sơ (VND) | 1,000,000 | 544 | 80.9% | 4.28% | 144.1 tỷ |
| Tỷ lệ thu hồi được xe | 0.4 | 544 | 80.9% | 4.28% | 167.9 tỷ |
| Tỷ lệ thu hồi được xe | 0.8 | 544 | 80.9% | 4.28% | 170.0 tỷ |
| Mức giảm giá khi thanh lý | 0.2 | 544 | 80.9% | 4.28% | 169.1 tỷ |
| Mức giảm giá khi thanh lý | 0.45 | 544 | 80.9% | 4.28% | 168.5 tỷ |
| Khấu hao xe máy/năm | 0.08 | 544 | 80.9% | 4.28% | 169.0 tỷ |
| Khấu hao xe máy/năm | 0.18 | 544 | 80.9% | 4.28% | 168.9 tỷ |
| Khấu hao ô tô/năm | 0.07 | 544 | 80.9% | 4.28% | 168.9 tỷ |
| Khấu hao ô tô/năm | 0.15 | 544 | 80.9% | 4.28% | 168.9 tỷ |
| Số tháng tới lúc bán được xe | 2 | 544 | 80.9% | 4.28% | 169.0 tỷ |
| Số tháng tới lúc bán được xe | 9 | 544 | 80.9% | 4.28% | 168.8 tỷ |
| Chi phí thu hồi theo giá bán | 0.03 | 544 | 80.9% | 4.28% | 169.0 tỷ |
| Chi phí thu hồi theo giá bán | 0.15 | 544 | 80.9% | 4.28% | 168.8 tỷ |
| Chi phí cố định thu hồi xe máy (VND) | 500,000 | 544 | 80.9% | 4.28% | 169.0 tỷ |
| Chi phí cố định thu hồi xe máy (VND) | 2,000,000 | 544 | 80.9% | 4.28% | 168.7 tỷ |
| Chi phí cố định thu hồi ô tô (VND) | 4,000,000 | 544 | 80.9% | 4.28% | 169.0 tỷ |
| Chi phí cố định thu hồi ô tô (VND) | 15,000,000 | 544 | 80.9% | 4.28% | 168.9 tỷ |
| Tỷ lệ đòi được khi mất xe | 0 | 544 | 80.9% | 4.28% | 168.7 tỷ |
| Tỷ lệ đòi được khi mất xe | 0.25 | 544 | 80.9% | 4.28% | 169.3 tỷ |
| Tỷ lệ khoản xấu lên 90+ | 0.2 | 544 | 80.9% | 4.28% | 170.1 tỷ |
| Tỷ lệ khoản xấu lên 90+ | 0.4 | 544 | 80.9% | 4.28% | 168.6 tỷ |
| Trần nợ xấu chấp nhận | 0.04 | 550 | 76.1% | 3.87% | 162.6 tỷ |
| Trần nợ xấu chấp nhận | 0.07 | 514 | 95.3% | 6.50% | 178.9 tỷ |

**Tất cả bất lợi cùng lúc:** ngưỡng 619, duyệt 5.1%, lợi nhuận -38.2 tỷ
(giữ ngưỡng đề xuất thì lợi nhuận -489.6 tỷ).

## Việc cần làm trước khi áp dụng

1. Kiểm định lại trên hồ sơ cầm cố thật có ngày nộp đơn (out-of-time).
2. Thay các giả định chi phí và thu hồi bằng số thực tế.
3. Chạy thử song song (champion/challenger) và theo dõi theo `reports/monitoring.md`.
