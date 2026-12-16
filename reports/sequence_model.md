# Mô hình chuỗi trên lịch sử trả góp

Sinh bởi `python -m f88cs.models.sequence`; số liệu ở `reports/metrics/sequence.json`.

## Thiết kế

- Đầu vào: tối đa 50 kỳ trả góp gần nhất của mỗi khách (đã cộng các lần trả trong cùng kỳ), mỗi kỳ gồm
  số ngày trễ, số ngày sớm, tỷ lệ trả, cờ trả thiếu, số tiền kỳ (log) và độ cũ.
- 95.3% hồ sơ có lịch sử; còn lại nhận tỷ lệ xấu của nhóm không có lịch sử trên train.
- GRU một lớp, 5 fold như LightGBM, dừng sớm trên valid, chạy CPU.
- Blend: hồi quy logistic trên logit LightGBM và logit GRU, fit trên valid.

## Kết quả trên holdout

| Mô hình | AUC |
|---|---:|
| GRU (chỉ lịch sử trả góp) | 0.6428 |
| LightGBM | 0.7929 |
| Blend | 0.7928 |

## Quyết định: DROP

Luật đặt trước: giữ nếu blend hơn LightGBM ít nhất 0.003. Thực tế chênh -0.0001.
Bỏ: mức tăng không đủ bù chi phí vận hành và giải thích thêm một mô hình chuỗi.

LightGBM đã dùng các biến tổng hợp thủ công từ cùng bảng này (tỷ lệ trễ, số ngày trễ 6 kỳ gần nhất...), nên phần
thông tin mà mô hình chuỗi thêm được là phần các tổng hợp đó bỏ sót. AUC cross-validation LightGBM: 0.7908.

## Hạn chế

- Chưa thử Transformer, chưa thêm chuỗi POS/bureau_balance, chưa dò siêu tham số rộng.
- 4/5 fold chạy hết trần 12 epoch, nên AUC riêng của GRU có thể còn tăng nếu huấn luyện lâu hơn.
- Kết luận chỉ áp dụng cho cấu hình này, không phải cho mọi kiến trúc chuỗi.
