-- Trạng thái tháng thẻ tín dụng trước đây, tổng hợp 1 dòng/khách.
WITH m AS (
    SELECT
        *,
        AMT_BALANCE / nullif(AMT_CREDIT_LIMIT_ACTUAL, 0) AS utilization,
        AMT_PAYMENT_TOTAL_CURRENT / nullif(AMT_INST_MIN_REGULARITY, 0) AS payment_to_min
    FROM raw_credit_card_balance
)
SELECT
    SK_ID_CURR,
    count(DISTINCT SK_ID_PREV) AS cc_card_count,  -- số thẻ
    count(*) AS cc_months,  -- số tháng quan sát
    avg(AMT_BALANCE) AS cc_balance_mean,  -- dư nợ thẻ trung bình
    max(AMT_BALANCE) AS cc_balance_max,  -- dư nợ thẻ lớn nhất
    avg(AMT_CREDIT_LIMIT_ACTUAL) AS cc_limit_mean,  -- hạn mức trung bình
    avg(utilization) AS cc_utilization_mean,  -- mức dùng hạn mức trung bình
    max(utilization) AS cc_utilization_max,  -- mức dùng hạn mức cao nhất
    avg(utilization) FILTER (WHERE MONTHS_BALANCE >= -3) AS cc_utilization_3m,  -- mức dùng hạn mức 3 tháng
    avg(utilization) FILTER (WHERE MONTHS_BALANCE >= -12) AS cc_utilization_12m,  -- mức dùng hạn mức 12 tháng
    sum(AMT_DRAWINGS_CURRENT) AS cc_drawings_sum,  -- tổng tiền đã rút/chi
    sum(AMT_DRAWINGS_ATM_CURRENT) AS cc_atm_drawings_sum,  -- tổng tiền rút ATM
    sum(AMT_DRAWINGS_ATM_CURRENT) / nullif(sum(AMT_DRAWINGS_CURRENT), 0) AS cc_atm_share,  -- tỷ trọng rút ATM
    sum(CNT_DRAWINGS_CURRENT) AS cc_drawings_count,  -- số lần rút/chi
    avg(CNT_DRAWINGS_ATM_CURRENT) AS cc_atm_count_mean,  -- số lần rút ATM mỗi tháng
    avg(payment_to_min) AS cc_payment_to_min_mean,  -- số trả / mức tối thiểu
    avg(CAST(payment_to_min < 1 AS INTEGER)) AS cc_below_min_share,  -- tỷ lệ tháng trả dưới tối thiểu
    avg(AMT_PAYMENT_TOTAL_CURRENT) AS cc_payment_mean,  -- số tiền trả mỗi tháng
    max(SK_DPD) AS cc_dpd_max,  -- DPD lớn nhất
    max(SK_DPD_DEF) AS cc_dpd_def_max,  -- DPD lớn nhất (bỏ nợ nhỏ)
    avg(CAST(SK_DPD > 0 AS INTEGER)) AS cc_late_share,  -- tỷ lệ tháng trễ
    max(CNT_INSTALMENT_MATURE_CUM) AS cc_mature_instalments,  -- số kỳ đã đến hạn trên thẻ
    avg(AMT_TOTAL_RECEIVABLE) AS cc_receivable_mean  -- tổng phải thu trung bình
FROM m
GROUP BY SK_ID_CURR
