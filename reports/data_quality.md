# Chất lượng dữ liệu Home Credit

Sinh tự động bởi `python -m f88cs.data.profile`; số liệu gốc ở `reports/metrics/data_profile.json`.

Tỷ lệ TARGET = 1 trên tập train: 0.0807.

## Quy mô, khóa và mức thiếu

| Bảng | Số dòng | Số cột | Khóa kỳ vọng | Dòng trùng khóa | Cột thiếu > 50% |
|---|---:|---:|---|---:|---:|
| raw_application_train | 307,511 | 122 | SK_ID_CURR | 0 | 41 |
| raw_application_test | 48,744 | 121 | SK_ID_CURR | 0 | 29 |
| raw_bureau | 1,716,428 | 17 | SK_ID_BUREAU | 0 | 2 |
| raw_bureau_balance | 27,299,925 | 3 | SK_ID_BUREAU, MONTHS_BALANCE | 0 | 0 |
| raw_previous_application | 1,670,214 | 37 | SK_ID_PREV | 0 | 4 |
| raw_pos_cash_balance | 10,001,358 | 8 | SK_ID_PREV, MONTHS_BALANCE | 0 | 0 |
| raw_installments_payments | 13,605,401 | 8 | SK_ID_PREV, NUM_INSTALMENT_NUMBER | 743,407 | 0 |
| raw_credit_card_balance | 3,840,312 | 23 | SK_ID_PREV, MONTHS_BALANCE | 0 | 0 |

`raw_installments_payments` trùng khóa là bình thường: một kỳ có thể được trả làm nhiều lần hoặc đổi lịch (NUM_INSTALMENT_VERSION), nên khi tổng hợp phải cộng theo kỳ trước.

## Quan hệ 1-n

| Bảng con.khóa | Số khóa | Dòng/khóa TB | Dòng/khóa max | Dòng mồ côi |
|---|---:|---:|---:|---:|
| raw_bureau.SK_ID_CURR | 305,811 | 5.61 | 116 | 0 |
| raw_bureau_balance.SK_ID_BUREAU | 817,395 | 33.40 | 97 | 3,120,184 |
| raw_previous_application.SK_ID_CURR | 338,857 | 4.93 | 77 | 0 |
| raw_pos_cash_balance.SK_ID_PREV | 936,325 | 10.68 | 96 | 340,561 |
| raw_installments_payments.SK_ID_PREV | 997,752 | 13.64 | 293 | 1,250,826 |
| raw_credit_card_balance.SK_ID_PREV | 104,307 | 36.82 | 96 | 1,082,816 |

Dòng mồ côi (không tìm thấy bảng cha) bị bỏ tự nhiên khi join về SK_ID_CURR.

## Giá trị bất thường và cách xử lý

| Vấn đề | Số dòng | Xử lý |
|---|---:|---|
| DAYS_EMPLOYED = 365243 (khoảng 1000 năm): mã thay cho 'không đi làm' | 55,374 | coi là thiếu, thêm cờ |
| CODE_GENDER = 'XNA' | 4 | coi là thiếu |
| AMT_INCOME_TOTAL > 10 triệu (đơn vị gốc), ngoại lai rất xa | 3 | dùng phân vị, không dùng giá trị thô khi quy đổi |
| Có ô tô nhưng thiếu OWN_CAR_AGE | 5 | lấy mẫu tuổi xe từ nhóm cùng phân vị thu nhập |
| previous_application.DAYS_FIRST_DRAWING = 365243 | 934,444 | coi là thiếu |
| previous_application.DAYS_TERMINATION = 365243 | 225,913 | coi là thiếu |
| bureau.DAYS_CREDIT_ENDDATE < -40000 (hơn 100 năm trước) | 134 | coi là thiếu |
| bureau.AMT_CREDIT_SUM_DEBT < 0 | 8,418 | kẹp về 0 |
| Kỳ trả góp không có ngày/số tiền thanh toán | 2,905 | giữ lại, đánh dấu là chưa trả |

## Cột thiếu nhiều nhất mỗi bảng

- `raw_application_train`: COMMONAREA_AVG (69.9%), COMMONAREA_MODE (69.9%), COMMONAREA_MEDI (69.9%), NONLIVINGAPARTMENTS_AVG (69.4%), NONLIVINGAPARTMENTS_MODE (69.4%)
- `raw_application_test`: COMMONAREA_AVG (68.7%), COMMONAREA_MODE (68.7%), COMMONAREA_MEDI (68.7%), NONLIVINGAPARTMENTS_AVG (68.4%), NONLIVINGAPARTMENTS_MODE (68.4%)
- `raw_bureau`: AMT_ANNUITY (71.5%), AMT_CREDIT_MAX_OVERDUE (65.5%), DAYS_ENDDATE_FACT (36.9%), AMT_CREDIT_SUM_LIMIT (34.5%), AMT_CREDIT_SUM_DEBT (15.0%)
- `raw_bureau_balance`: không thiếu
- `raw_previous_application`: RATE_INTEREST_PRIMARY (99.6%), RATE_INTEREST_PRIVILEGED (99.6%), AMT_DOWN_PAYMENT (53.6%), RATE_DOWN_PAYMENT (53.6%), NAME_TYPE_SUITE (49.1%)
- `raw_pos_cash_balance`: CNT_INSTALMENT_FUTURE (0.3%), CNT_INSTALMENT (0.3%)
- `raw_installments_payments`: DAYS_ENTRY_PAYMENT (0.0%), AMT_PAYMENT (0.0%)
- `raw_credit_card_balance`: AMT_PAYMENT_CURRENT (20.0%), AMT_DRAWINGS_ATM_CURRENT (19.5%), AMT_DRAWINGS_OTHER_CURRENT (19.5%), AMT_DRAWINGS_POS_CURRENT (19.5%), CNT_DRAWINGS_ATM_CURRENT (19.5%)

## Giới hạn

- Không có ngày nộp đơn (chỉ có mốc tương đối DAYS_*), nên không chia out-of-time được.
- Định nghĩa TARGET của Home Credit không công bố số ngày trễ cụ thể.
