-- Lịch sử tín dụng ở tổ chức khác (bureau + bureau_balance), tổng hợp 1 dòng/khách.
WITH monthly AS (
    SELECT
        SK_ID_BUREAU,
        count(*) AS n_months,
        count(*) FILTER (WHERE STATUS IN ('1', '2', '3', '4', '5')) AS n_late,
        max(CASE WHEN STATUS IN ('0', '1', '2', '3', '4', '5') THEN CAST(STATUS AS INTEGER) END) AS worst_status,
        count(*) FILTER (WHERE STATUS IN ('1', '2', '3', '4', '5') AND MONTHS_BALANCE >= -12) AS n_late_12m,
        arg_max(STATUS, MONTHS_BALANCE) AS last_status
    FROM raw_bureau_balance
    GROUP BY SK_ID_BUREAU
),
loans AS (
    SELECT
        b.*,
        CASE WHEN b.DAYS_CREDIT_ENDDATE < -40000 THEN NULL ELSE b.DAYS_CREDIT_ENDDATE END AS enddate,
        greatest(b.AMT_CREDIT_SUM_DEBT, 0) AS debt,
        m.n_months, m.n_late, m.worst_status, m.n_late_12m, m.last_status
    FROM raw_bureau b
    LEFT JOIN monthly m USING (SK_ID_BUREAU)
)
SELECT
    SK_ID_CURR,
    count(*) AS bureau_loan_count,  -- số khoản vay ở tổ chức khác
    count(*) FILTER (WHERE CREDIT_ACTIVE = 'Active') AS bureau_active_count,  -- số khoản đang mở
    count(*) FILTER (WHERE CREDIT_ACTIVE = 'Closed') AS bureau_closed_count,  -- số khoản đã đóng
    count(*) FILTER (WHERE CREDIT_ACTIVE IN ('Bad debt', 'Sold')) AS bureau_bad_sold_count,  -- số khoản nợ xấu hoặc đã bán nợ
    avg(CAST(CREDIT_ACTIVE = 'Active' AS INTEGER)) AS bureau_active_share,  -- tỷ trọng khoản đang mở
    count(DISTINCT CREDIT_TYPE) AS bureau_credit_type_count,  -- số loại tín dụng khác nhau
    count(*) FILTER (WHERE CREDIT_TYPE = 'Microloan') AS bureau_microloan_count,  -- số khoản vay vi mô
    count(*) FILTER (WHERE CREDIT_TYPE = 'Credit card') AS bureau_card_count,  -- số thẻ tín dụng ở nơi khác
    count(*) FILTER (WHERE DAYS_CREDIT >= -365) AS bureau_new_loans_12m,  -- số khoản mở trong 12 tháng
    max(DAYS_CREDIT) AS bureau_days_since_last_credit,  -- khoản mở gần nhất (ngày, âm)
    min(DAYS_CREDIT) AS bureau_days_since_first_credit,  -- khoản mở xa nhất (ngày, âm)
    avg(DAYS_CREDIT) AS bureau_days_credit_mean,  -- tuổi khoản vay trung bình (ngày, âm)
    max(enddate) AS bureau_enddate_max,  -- ngày đáo hạn xa nhất
    min(enddate) FILTER (WHERE CREDIT_ACTIVE = 'Active') AS bureau_active_enddate_min,  -- đáo hạn gần nhất của khoản đang mở
    max(DAYS_ENDDATE_FACT) AS bureau_last_closed_days,  -- ngày đóng khoản gần nhất
    sum(AMT_CREDIT_SUM) AS bureau_credit_sum,  -- tổng hạn mức/số tiền đã cấp
    avg(AMT_CREDIT_SUM) AS bureau_credit_mean,  -- số tiền cấp trung bình
    max(AMT_CREDIT_SUM) AS bureau_credit_max,  -- khoản cấp lớn nhất
    sum(debt) AS bureau_debt_sum,  -- tổng dư nợ còn lại
    sum(debt) / nullif(sum(AMT_CREDIT_SUM), 0) AS bureau_debt_ratio,  -- dư nợ / số tiền cấp
    sum(debt) FILTER (WHERE CREDIT_ACTIVE = 'Active')
        / nullif(sum(AMT_CREDIT_SUM) FILTER (WHERE CREDIT_ACTIVE = 'Active'), 0) AS bureau_active_debt_ratio,  -- dư nợ / cấp của khoản đang mở
    sum(AMT_CREDIT_SUM_LIMIT) AS bureau_limit_sum,  -- tổng hạn mức thẻ còn lại
    sum(AMT_CREDIT_SUM_OVERDUE) AS bureau_overdue_sum,  -- tổng dư nợ quá hạn hiện tại
    max(CREDIT_DAY_OVERDUE) AS bureau_day_overdue_max,  -- số ngày quá hạn hiện tại lớn nhất
    count(*) FILTER (WHERE CREDIT_DAY_OVERDUE > 0) AS bureau_overdue_loan_count,  -- số khoản đang quá hạn
    max(AMT_CREDIT_MAX_OVERDUE) AS bureau_max_overdue_amount,  -- số tiền quá hạn lớn nhất từng ghi nhận
    sum(CNT_CREDIT_PROLONG) AS bureau_prolong_count,  -- số lần gia hạn
    sum(AMT_ANNUITY) AS bureau_annuity_sum,  -- tổng kỳ trả ở nơi khác
    sum(n_months) AS bureau_bb_months,  -- tổng số tháng có trạng thái
    sum(n_late) AS bureau_bb_late_months,  -- số tháng trễ hạn
    sum(n_late) / nullif(sum(n_months), 0) AS bureau_bb_late_share,  -- tỷ lệ tháng trễ hạn
    sum(n_late_12m) AS bureau_bb_late_months_12m,  -- số tháng trễ trong 12 tháng gần nhất
    max(worst_status) AS bureau_bb_worst_status,  -- nhóm quá hạn xấu nhất (0-5)
    count(*) FILTER (WHERE last_status IN ('1', '2', '3', '4', '5')) AS bureau_bb_currently_late_count  -- số khoản đang trễ ở tháng gần nhất
FROM loans
GROUP BY SK_ID_CURR
