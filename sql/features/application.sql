-- Hồ sơ hiện tại (train + test): giữ cột gốc, làm sạch mã thiếu và thêm tỷ lệ. Không đọc nhãn.
WITH app AS (
    SELECT * EXCLUDE (TARGET) FROM raw_application_train
    UNION ALL BY NAME
    SELECT * FROM raw_application_test
)
SELECT
    * REPLACE (
        nullif(DAYS_EMPLOYED, 365243) AS DAYS_EMPLOYED,
        nullif(CODE_GENDER, 'XNA') AS CODE_GENDER
    ),
    CAST(DAYS_EMPLOYED = 365243 AS INTEGER) AS app_not_employed_flag,  -- DAYS_EMPLOYED mang mã 365243 (không đi làm)
    AMT_CREDIT / nullif(AMT_INCOME_TOTAL, 0) AS app_credit_income_ratio,  -- số tiền vay / thu nhập
    AMT_ANNUITY / nullif(AMT_INCOME_TOTAL, 0) AS app_annuity_income_ratio,  -- kỳ trả / thu nhập
    AMT_CREDIT / nullif(AMT_ANNUITY, 0) AS app_credit_annuity_ratio,  -- số kỳ trả (vay / kỳ trả)
    AMT_CREDIT / nullif(AMT_GOODS_PRICE, 0) AS app_credit_goods_ratio,  -- số tiền vay / giá hàng hóa
    AMT_INCOME_TOTAL / nullif(CNT_FAM_MEMBERS, 0) AS app_income_per_person,  -- thu nhập trên mỗi thành viên hộ
    DAYS_BIRTH / -365.25 AS app_age_years,  -- tuổi (năm)
    nullif(DAYS_EMPLOYED, 365243) / nullif(DAYS_BIRTH, 0) AS app_employed_age_ratio,  -- thời gian đi làm / tuổi
    list_avg([x FOR x IN [EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3] IF x IS NOT NULL]) AS app_ext_source_mean,  -- trung bình điểm ngoài
    list_min([x FOR x IN [EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3] IF x IS NOT NULL]) AS app_ext_source_min,  -- điểm ngoài thấp nhất
    list_max([x FOR x IN [EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3] IF x IS NOT NULL]) AS app_ext_source_max,  -- điểm ngoài cao nhất
    len([x FOR x IN [EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3] IF x IS NOT NULL]) AS app_ext_source_count,  -- số điểm ngoài có giá trị
    EXT_SOURCE_1 * EXT_SOURCE_2 * EXT_SOURCE_3 AS app_ext_source_prod,  -- tích ba điểm ngoài
    FLAG_DOCUMENT_2 + FLAG_DOCUMENT_3 + FLAG_DOCUMENT_4 + FLAG_DOCUMENT_5 + FLAG_DOCUMENT_6 + FLAG_DOCUMENT_7
        + FLAG_DOCUMENT_8 + FLAG_DOCUMENT_9 + FLAG_DOCUMENT_10 + FLAG_DOCUMENT_11 + FLAG_DOCUMENT_12
        + FLAG_DOCUMENT_13 + FLAG_DOCUMENT_14 + FLAG_DOCUMENT_15 + FLAG_DOCUMENT_16 + FLAG_DOCUMENT_17
        + FLAG_DOCUMENT_18 + FLAG_DOCUMENT_19 + FLAG_DOCUMENT_20 + FLAG_DOCUMENT_21 AS app_document_count  -- số giấy tờ đã nộp
FROM app
