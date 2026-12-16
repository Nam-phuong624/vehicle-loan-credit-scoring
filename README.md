# Chấm điểm tín dụng cho khoản vay cầm cố đăng ký xe

Dự án cá nhân: xây mô hình xác suất vỡ nợ (PD), chiến lược ngưỡng duyệt và tổn thất kỳ vọng cho bối cảnh
cho vay cầm cố đăng ký xe máy/ô tô tại Việt Nam.

- **Dữ liệu thật:** Home Credit Default Risk (Kaggle).
- **Dữ liệu mô phỏng (SIMULATED):** bối cảnh Việt Nam (VND, vùng), tài sản bảo đảm và kết cục thu hồi,
  sinh theo quy tắc trong `docs/synthetic_rules.md`, neo vào các số liệu công bố trong `config/anchors.yaml`.
- Đây không phải dữ liệu của F88 và mô hình chưa chạy với khách hàng thật.

## Cấu trúc

```
config/    tham số chung và bảng neo số liệu
docs/      quy tắc sinh dữ liệu và tài liệu phân tích
sql/       nạp dữ liệu và kho đặc trưng (DuckDB)
src/f88cs/ mã nguồn Python
tests/     unit test
reports/   số liệu và biểu đồ đầu ra
```

## Cài đặt

Cần Python 3.11 trở lên (đã chạy với 3.12).

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Dữ liệu

Tải bộ dữ liệu từ trang cuộc thi Home Credit Default Risk trên Kaggle (phải chấp nhận điều khoản) và giải nén
các file `.csv` vào `data/raw/`. Dữ liệu gốc không được đưa lên repo theo điều khoản cuộc thi.
