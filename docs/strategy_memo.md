# Memo: ngưỡng duyệt khoản vay cầm cố đăng ký xe

> Sinh bởi `python -m f88cs.strategy.cutoff`; số liệu ở `reports/metrics/strategy.json` và
> `reports/tables/cutoff_table.csv`. Người vay là khách Home Credit, khoản vay và tài sản bảo đảm là **SIMULATED**.
> Đây là khung phân tích, chưa phải bằng chứng về lợi nhuận của một danh mục thật.

## Khuyến nghị

**Duyệt hồ sơ có điểm từ 544 trở lên.** Trên holdout: tỷ lệ duyệt 80.9%, tỷ lệ
nợ xấu trong nhóm được duyệt 4.30%, lợi nhuận kỳ vọng 169.0 tỷ VND.

So sánh:

| Phương án | Ngưỡng | Tỷ lệ duyệt | Nợ xấu | Lợi nhuận kỳ vọng |
|---|---:|---:|---:|---:|
| Đề xuất (nợ xấu <= 5%) | 544 | 80.9% | 4.30% | 169.0 tỷ |
| Lợi nhuận cao nhất, không ràng buộc | 514 | 95.3% | 6.51% | 179.0 tỷ |
| Duyệt tất cả | 450 | 100.0% | 8.07% | 177.3 tỷ |

Điểm quan trọng cho người quyết định: với giả định cơ sở, **trần nợ xấu mới là thứ quyết định ngưỡng**, không phải lợi nhuận. Chênh lệch lợi nhuận giữa hai dòng đầu là cái giá của khẩu vị rủi ro; ban điều hành cần chọn trần này.

**Cảnh báo:** tổn thất mô phỏng chỉ khoảng 0.40% dư nợ mỗi năm, trong khi chi phí dự phòng
F88 2025 tương đương 17.0%. Lợi nhuận ở bảng trên vì vậy **cao hơn thực tế**. Khi nhân tổn
thất từng khoản x43 (chặn ở dư nợ lúc vỡ) để tiến tới mức đó, ngưỡng thành 566, duyệt 60.6%, lợi nhuận
83.1 tỷ VND (giữ ngưỡng đề xuất: 63.3 tỷ). Nếu tổn thất thực tế gần mức này,
nên bắt đầu ở ngưỡng chặt hơn đó.

### Theo loại tài sản (ở ngưỡng đề xuất)

| Tài sản | Tỷ lệ duyệt | Nợ xấu | Tổng giải ngân (VND) | Tổn thất / giải ngân | Lợi nhuận / giải ngân |
|---|---:|---:|---:|---:|---:|
| Xe máy | 80.6% | 4.30% | 289.3 tỷ | 0.55% | 30.8% |
| Ô tô | 83.6% | 4.30% | 618.0 tỷ | 0.15% | 12.9% |

Thu hồi: ô tô: lên 90+ 11.5%, LGD khi 90+ 40.0%, LGD gộp 4.6%; xe máy: lên 90+ 38.1%, LGD khi 90+ 40.0%, LGD gộp 15.2%. Ô tô tổn thất thấp hơn chủ yếu vì ít đi tiếp lên 90+, điều này được dựng theo số xóa nợ ròng F88
công bố chứ không phải học từ dữ liệu.

### Bảng ngưỡng (holdout)

| Ngưỡng điểm | Tỷ lệ duyệt | Nợ xấu | Tổn thất kỳ vọng | Lợi nhuận kỳ vọng |
|---:|---:|---:|---:|---:|
| 450 | 100.0% | 8.07% | 5.2 tỷ | 177.3 tỷ |
| 500 | 98.1% | 7.25% | 4.6 tỷ | 178.9 tỷ |
| 514 | 95.3% | 6.51% | 4.1 tỷ | 179.0 tỷ |
| 527 | 90.8% | 5.61% | 3.5 tỷ | 177.4 tỷ |
| 536 | 86.1% | 4.95% | 3.0 tỷ | 174.2 tỷ |
| 544 | 80.9% | 4.30% | 2.5 tỷ | 169.0 tỷ |
| 550 | 76.1% | 3.85% | 2.2 tỷ | 162.5 tỷ |
| 556 | 70.8% | 3.45% | 1.8 tỷ | 155.1 tỷ |
| 561 | 66.0% | 3.12% | 1.6 tỷ | 147.5 tỷ |
| 566 | 60.6% | 2.79% | 1.3 tỷ | 138.2 tỷ |
| 570 | 56.0% | 2.50% | 1.1 tỷ | 129.9 tỷ |
| 574 | 51.3% | 2.32% | 1.0 tỷ | 121.0 tỷ |
| 578 | 46.3% | 2.10% | 0.8 tỷ | 110.8 tỷ |
| 582 | 41.4% | 1.98% | 0.7 tỷ | 100.1 tỷ |
| 586 | 36.2% | 1.78% | 0.5 tỷ | 89.0 tỷ |
| 591 | 30.2% | 1.60% | 0.4 tỷ | 76.4 tỷ |
| 595 | 25.4% | 1.32% | 0.3 tỷ | 65.5 tỷ |
| 599 | 20.8% | 1.17% | 0.2 tỷ | 54.8 tỷ |
| 604 | 15.7% | 1.06% | 0.2 tỷ | 41.7 tỷ |
| 611 | 9.8% | 0.71% | 0.1 tỷ | 27.0 tỷ |
| 619 | 5.2% | 0.57% | 0.0 tỷ | 15.0 tỷ |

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
| Lãi suất hiệu dụng/năm (gồm phí) | 0.6 | 619 | 5.2% | 0.57% | -11.3 tỷ |
| Lãi suất hiệu dụng/năm (gồm phí) | 1.4 | 544 | 80.9% | 4.30% | 169.8 tỷ |
| Tỷ lệ lãi phí thực thu so với hợp đồng | 0.6 | 619 | 5.2% | 0.57% | -1.2 tỷ |
| Tỷ lệ lãi phí thực thu so với hợp đồng | 0.95 | 544 | 80.9% | 4.30% | 246.7 tỷ |
| Chi phí vốn/năm | 0.1 | 544 | 80.9% | 4.30% | 214.3 tỷ |
| Chi phí vốn/năm | 0.18 | 544 | 80.9% | 4.30% | 123.7 tỷ |
| Chi phí vận hành/năm trên dư nợ | 0.2 | 544 | 80.9% | 4.30% | 248.2 tỷ |
| Chi phí vận hành/năm trên dư nợ | 0.45 | 619 | 5.2% | 0.57% | -2.0 tỷ |
| Chi phí giải ngân mỗi hồ sơ (VND) | 200,000 | 544 | 80.9% | 4.30% | 183.9 tỷ |
| Chi phí giải ngân mỗi hồ sơ (VND) | 1,000,000 | 544 | 80.9% | 4.30% | 144.1 tỷ |
| Tỷ lệ thu hồi được xe | 0.4 | 544 | 80.9% | 4.30% | 167.7 tỷ |
| Tỷ lệ thu hồi được xe | 0.8 | 544 | 80.9% | 4.30% | 170.3 tỷ |
| Mức giảm giá khi thanh lý | 0.2 | 544 | 80.9% | 4.30% | 169.0 tỷ |
| Mức giảm giá khi thanh lý | 0.45 | 544 | 80.9% | 4.30% | 168.9 tỷ |
| Tỷ lệ khoản xấu lên 90+ | 0.2 | 544 | 80.9% | 4.30% | 170.1 tỷ |
| Tỷ lệ khoản xấu lên 90+ | 0.4 | 544 | 80.9% | 4.30% | 168.6 tỷ |
| Trần nợ xấu chấp nhận | 0.04 | 550 | 76.1% | 3.85% | 162.5 tỷ |
| Trần nợ xấu chấp nhận | 0.07 | 514 | 95.3% | 6.51% | 179.0 tỷ |

**Tất cả bất lợi cùng lúc:** ngưỡng 619, duyệt 5.2%, lợi nhuận -39.5 tỷ
(giữ ngưỡng đề xuất thì lợi nhuận -488.6 tỷ).

## Việc cần làm trước khi áp dụng

1. Kiểm định lại trên hồ sơ cầm cố thật có ngày nộp đơn (out-of-time).
2. Thay các giả định chi phí và thu hồi bằng số thực tế.
3. Chạy thử song song (champion/challenger) và theo dõi theo `reports/monitoring.md`.
