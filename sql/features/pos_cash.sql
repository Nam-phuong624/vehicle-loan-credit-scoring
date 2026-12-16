-- Trạng thái tháng khoản vay POS/tiền mặt trước đây, tổng hợp 1 dòng/khách.
WITH contract AS (
    SELECT
        SK_ID_CURR, SK_ID_PREV,
        arg_max(NAME_CONTRACT_STATUS, MONTHS_BALANCE) AS last_status,
        arg_max(CNT_INSTALMENT_FUTURE, MONTHS_BALANCE) AS remaining,
        arg_max(SK_DPD_DEF, MONTHS_BALANCE) AS last_dpd
    FROM raw_pos_cash_balance
    GROUP BY SK_ID_CURR, SK_ID_PREV
),
per_contract AS (
    SELECT
        SK_ID_CURR,
        count(*) AS pos_contract_count,
        count(*) FILTER (WHERE last_status = 'Completed') AS pos_completed_count,
        count(*) FILTER (WHERE last_status = 'Active') AS pos_active_count,
        sum(remaining) FILTER (WHERE last_status = 'Active') AS pos_remaining_instalments,
        max(last_dpd) AS pos_last_dpd_def_max
    FROM contract
    GROUP BY SK_ID_CURR
),
monthly AS (
    SELECT
        SK_ID_CURR,
        count(*) AS pos_months,
        max(SK_DPD) AS pos_dpd_max,
        max(SK_DPD_DEF) AS pos_dpd_def_max,
        avg(SK_DPD) AS pos_dpd_mean,
        count(*) FILTER (WHERE SK_DPD > 0) AS pos_late_months,
        avg(CAST(SK_DPD > 0 AS INTEGER)) AS pos_late_share,
        avg(CAST(SK_DPD > 0 AS INTEGER)) FILTER (WHERE MONTHS_BALANCE >= -12) AS pos_late_share_12m,
        max(SK_DPD_DEF) FILTER (WHERE MONTHS_BALANCE >= -12) AS pos_dpd_def_max_12m,
        max(MONTHS_BALANCE) AS pos_latest_month,
        avg(CNT_INSTALMENT) AS pos_term_mean
    FROM raw_pos_cash_balance
    GROUP BY SK_ID_CURR
)
SELECT
    m.SK_ID_CURR,
    c.pos_contract_count AS pos_contract_count,  -- số hợp đồng POS/tiền mặt
    c.pos_completed_count AS pos_completed_count,  -- số hợp đồng đã hoàn tất
    c.pos_active_count AS pos_active_count,  -- số hợp đồng đang chạy
    c.pos_remaining_instalments AS pos_remaining_instalments,  -- số kỳ còn lại của hợp đồng đang chạy
    c.pos_last_dpd_def_max AS pos_last_dpd_def_max,  -- DPD (bỏ nợ nhỏ) ở tháng gần nhất
    m.pos_months AS pos_months,  -- số tháng quan sát
    m.pos_dpd_max AS pos_dpd_max,  -- DPD lớn nhất
    m.pos_dpd_def_max AS pos_dpd_def_max,  -- DPD lớn nhất (bỏ nợ nhỏ)
    m.pos_dpd_mean AS pos_dpd_mean,  -- DPD trung bình
    m.pos_late_months AS pos_late_months,  -- số tháng trễ
    m.pos_late_share AS pos_late_share,  -- tỷ lệ tháng trễ
    m.pos_late_share_12m AS pos_late_share_12m,  -- tỷ lệ tháng trễ trong 12 tháng
    m.pos_dpd_def_max_12m AS pos_dpd_def_max_12m,  -- DPD lớn nhất trong 12 tháng
    m.pos_latest_month AS pos_latest_month,  -- tháng quan sát gần nhất
    m.pos_term_mean AS pos_term_mean  -- kỳ hạn hợp đồng trung bình
FROM monthly m
LEFT JOIN per_contract c USING (SK_ID_CURR)
