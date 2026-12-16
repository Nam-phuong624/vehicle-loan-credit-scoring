-- Lịch sử trả từng kỳ. Một kỳ có thể được trả nhiều lần nên cộng theo kỳ trước khi tổng hợp.
WITH instalment AS (
    SELECT
        SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER,
        max(DAYS_INSTALMENT) AS due_day,
        max(AMT_INSTALMENT) AS due_amount,
        max(DAYS_ENTRY_PAYMENT) AS paid_day,
        coalesce(sum(AMT_PAYMENT), 0) AS paid_amount
    FROM raw_installments_payments
    GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER
),
scored AS (
    SELECT
        *,
        greatest(coalesce(paid_day - due_day, 0), 0) AS days_late,
        greatest(coalesce(due_day - paid_day, 0), 0) AS days_early,
        paid_amount / nullif(due_amount, 0) AS paid_ratio,
        greatest(due_amount - paid_amount, 0) AS shortfall,
        row_number() OVER (PARTITION BY SK_ID_CURR ORDER BY due_day DESC, SK_ID_PREV DESC,
                           NUM_INSTALMENT_NUMBER DESC) AS recency
    FROM instalment
)
SELECT
    SK_ID_CURR,
    count(*) AS ins_count,  -- số kỳ đã đến hạn
    count(DISTINCT SK_ID_PREV) AS ins_contract_count,  -- số hợp đồng có lịch trả
    avg(CAST(days_late > 0 AS INTEGER)) AS ins_late_share,  -- tỷ lệ kỳ trả trễ
    avg(CAST(days_late > 30 AS INTEGER)) AS ins_late30_share,  -- tỷ lệ kỳ trễ trên 30 ngày
    count(*) FILTER (WHERE days_late > 30) AS ins_late30_count,  -- số kỳ trễ trên 30 ngày
    max(days_late) AS ins_days_late_max,  -- số ngày trễ lớn nhất
    avg(days_late) AS ins_days_late_mean,  -- số ngày trễ trung bình
    avg(days_early) AS ins_days_early_mean,  -- số ngày trả sớm trung bình
    avg(paid_ratio) AS ins_paid_ratio_mean,  -- tỷ lệ số trả / số phải trả
    min(paid_ratio) AS ins_paid_ratio_min,  -- tỷ lệ trả thấp nhất
    avg(CAST(paid_ratio < 0.99 AS INTEGER)) AS ins_underpaid_share,  -- tỷ lệ kỳ trả thiếu
    sum(shortfall) AS ins_shortfall_sum,  -- tổng số tiền còn thiếu
    sum(paid_amount) / nullif(sum(due_amount), 0) AS ins_total_paid_ratio,  -- tổng đã trả / tổng phải trả
    sum(paid_amount) AS ins_paid_sum,  -- tổng số tiền đã trả
    avg(due_amount) AS ins_due_amount_mean,  -- số tiền mỗi kỳ trung bình
    count(*) FILTER (WHERE due_day >= -365) AS ins_count_12m,  -- số kỳ trong 12 tháng
    avg(CAST(days_late > 0 AS INTEGER)) FILTER (WHERE due_day >= -365) AS ins_late_share_12m,  -- tỷ lệ trả trễ 12 tháng
    max(days_late) FILTER (WHERE due_day >= -365) AS ins_days_late_max_12m,  -- số ngày trễ lớn nhất 12 tháng
    avg(paid_ratio) FILTER (WHERE due_day >= -365) AS ins_paid_ratio_12m,  -- tỷ lệ trả 12 tháng
    sum(shortfall) FILTER (WHERE due_day >= -365) AS ins_shortfall_12m,  -- số tiền thiếu 12 tháng
    avg(CAST(days_late > 0 AS INTEGER)) FILTER (WHERE recency <= 6) AS ins_late_share_last6,  -- tỷ lệ trễ 6 kỳ gần nhất
    avg(days_late) FILTER (WHERE recency <= 6) AS ins_days_late_mean_last6,  -- ngày trễ trung bình 6 kỳ gần nhất
    avg(days_early) FILTER (WHERE recency <= 12) AS ins_days_early_mean_last12,  -- ngày trả sớm 12 kỳ gần nhất
    avg(paid_ratio) FILTER (WHERE recency <= 6) AS ins_paid_ratio_last6,  -- tỷ lệ trả 6 kỳ gần nhất
    max(due_day) AS ins_last_due_day,  -- kỳ đến hạn gần nhất
    max(due_day) FILTER (WHERE days_late > 0) AS ins_last_late_day  -- lần trả trễ gần nhất
FROM scored
GROUP BY SK_ID_CURR
