# Chấm điểm tín dụng cho khoản vay cầm cố đăng ký xe

Dự án cá nhân: xây mô hình xác suất vỡ nợ (PD), chiến lược ngưỡng duyệt và tổn thất kỳ vọng cho bối cảnh cho vay
cầm cố đăng ký xe máy/ô tô tại Việt Nam, từ SQL tới lý do từ chối và giám sát.

- **Dữ liệu thật:** Home Credit Default Risk (Kaggle).
- **Dữ liệu mô phỏng (SIMULATED):** bối cảnh Việt Nam (VND, vùng), khoản vay, tài sản bảo đảm và kết cục thu hồi,
  sinh theo quy tắc và neo vào các số liệu công bố.
- Đây không phải dữ liệu của F88 và mô hình chưa chạy với khách hàng thật.

## Câu hỏi và nơi trả lời

| Câu hỏi | Tài liệu |
|---|---|
| Mô hình làm gì, tốt tới đâu, không nên dùng khi nào | [model card](docs/model_card.md) |
| Nên đặt ngưỡng duyệt ở đâu | [bản ghi nhớ chiến lược](docs/strategy_memo.md) |
| Kiểm định dữ liệu và mô hình | [báo cáo kiểm định](docs/validation_report.md) |
| Theo dõi sau khi dùng | [giám sát](reports/monitoring.md) |
| Vì sao một hồ sơ bị điểm thấp | [bảng mã lý do](docs/reason_code_catalog.csv) |
| Deep learning có đáng giữ không | [mô hình chuỗi](reports/sequence_model.md) |
| Dữ liệu mô phỏng được sinh thế nào | [quy tắc](docs/synthetic_rules.md), [số neo](config/anchors.yaml), [nhật ký nguồn](docs/anchors_log.md) |

## Cách chạy

Cần Python 3.11 trở lên (đã chạy với 3.12), khoảng 8 GB đĩa trống. Chạy trên CPU.

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cpu   # cho bước mô hình chuỗi
pip install -e .
```

Sau khi đặt dữ liệu vào `data/raw/` (mục Dữ liệu), một lệnh chạy hết từ file gốc tới lý do từ chối:

```bash
python -m f88cs.pipeline                  # tất cả các bước, hơn nửa giờ trên máy phổ thông
python -m f88cs.pipeline --list           # xem các bước
python -m f88cs.pipeline --from split     # chạy lại từ một bước
python -m pytest tests/unit -q            # unit test
```

Cùng dữ liệu và seed thì hai lần chạy liên tiếp trên cùng máy cho đầu ra giống hệt
(`reports/metrics/reproducibility.json`). Seed nằm ở `config/params.yaml`. `requirements-lock.txt` ghi phiên bản thư viện đã dùng (chưa gồm torch).

## Dữ liệu

Tải bộ dữ liệu từ trang cuộc thi Home Credit Default Risk trên Kaggle (phải chấp nhận điều khoản) và giải nén các
file `.csv` vào `data/raw/`. Dữ liệu gốc và dữ liệu mô phỏng theo khách hàng không được đưa lên repo theo điều khoản
cuộc thi. `data/manifest.json` ghi số dòng và sha256 của từng file để đối chiếu.

| Lớp | Nội dung | Thật hay mô phỏng |
|---|---|---|
| Hồ sơ vay, lịch sử tín dụng, lịch sử trả góp, nhãn | 8 bảng Home Credit | thật |
| Thu nhập VND, vùng, xe, số tiền và lãi suất vay | sinh theo quy tắc, không đọc nhãn | SIMULATED |
| Số ngày quá hạn, thu hồi, LGD | sinh nhất quán với nhãn thật, không làm biến đầu vào | SIMULATED |

Mô hình PD chỉ dùng biến thật. Lớp mô phỏng đi vào phần tổn thất kỳ vọng và chiến lược duyệt.

## Kết quả

Trên holdout 61,503 hồ sơ, không dùng để chọn bất cứ thứ gì trước đó:

| Mô hình | AUC | KS |
|---|---:|---:|
| Scorecard WoE + hồi quy logistic (25 biến) | 0.7607 | 0.3963 |
| **LightGBM (261 biến), mô hình chính** | **0.7929** | **0.4470** |
| GRU trên chuỗi trả góp | 0.6428 | |
| Blend LightGBM + GRU | 0.7928 | |

- PD sau hiệu chỉnh: ECE 0.0035, trung bình 0.0797 so với tỷ lệ xấu quan sát 0.0807.
- GRU bị bỏ: blend không hơn LightGBM tới mức tăng đã đặt trước (0.003).
- Ngưỡng duyệt đề xuất 544 điểm (trần nợ xấu 5%): duyệt 80.9%, nợ xấu trong nhóm duyệt 4.28%. Nếu tệp khách rủi ro
  hơn, ngưỡng cho lợi nhuận cao nhất chặt dần, tới 561 điểm ở tỷ lệ xấu 35%.
- LightGBM so với scorecard ở cùng nợ xấu 4.28%: duyệt 80.9% thay vì 74.4%.
- Không có điểm tín dụng bên ngoài (`EXT_SOURCE`): AUC còn 0.7727 ([chi tiết](reports/ablation_external_score.md)).
- PSI điểm giữa train và application_test: 0.0066. Một biến đầu vào (`app_credit_annuity_ratio`) lệch mạnh, CSI 1.46.
- Tỷ lệ duyệt thấp nhất chia cao nhất giữa các nhóm: 0.91 theo giới tính (không phải biến đầu vào), 0.77 theo tuổi.

## Hạn chế

- Người vay là khách Home Credit, không phải khách cầm cố đăng ký xe ở Việt Nam; con số không chuyển thẳng sang được.
- Dữ liệu không có ngày nộp đơn nên không kiểm định được out-of-time.
- Nhãn được giả định là trễ từ 30 ngày.
- Tổn thất mô phỏng thấp hơn nhiều so với chi phí dự phòng F88 công bố; lợi nhuận tuyệt đối không dùng được.
- LGD là công thức trên giả định (giá xe, khấu hao, thời gian, chi phí thu hồi), chưa ước lượng từ dữ liệu thu hồi thật.
- Nhiều tham số kinh tế là giả định; các số tài chính F88 lấy từ báo chí, chưa đối chiếu báo cáo tài chính.
- Một số số neo của GSO và ví dụ lãi suất chưa mở được nguồn gốc nên ghi là giả định.
- Số tiền vay xe máy mô phỏng thấp hơn mức tham khảo F88.
- Nhóm biến mạnh nhất là điểm đánh giá từ bên ngoài, không rõ nguồn gốc.

## Cấu trúc

```
config/    tham số chung và bảng neo số liệu
docs/      tài liệu phân tích và quy tắc sinh dữ liệu
sql/       nạp dữ liệu và kho đặc trưng (DuckDB)
src/f88cs/ mã nguồn Python
tests/     unit test
reports/   số liệu, bảng và biểu đồ đầu ra
models/    bảng điểm scorecard
```
