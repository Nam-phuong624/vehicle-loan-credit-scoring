-- Hồ sơ đã nộp trước đây tại cùng tổ chức, tổng hợp 1 dòng/khách.
WITH prev AS (
    SELECT
        *,
        row_number() OVER (PARTITION BY SK_ID_CURR ORDER BY DAYS_DECISION DESC, SK_ID_PREV DESC) AS recency,
        nullif(DAYS_TERMINATION, 365243) AS termination,
        nullif(DAYS_LAST_DUE, 365243) AS last_due,
        nullif(DAYS_FIRST_DUE, 365243) AS first_due
    FROM raw_previous_application
)
SELECT
    SK_ID_CURR,
    count(*) AS prev_app_count,  -- số hồ sơ trước đây
    count(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Approved') AS prev_approved_count,  -- số hồ sơ được duyệt
    count(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Refused') AS prev_refused_count,  -- số hồ sơ bị từ chối
    count(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Canceled') AS prev_canceled_count,  -- số hồ sơ bị hủy
    avg(CAST(NAME_CONTRACT_STATUS = 'Refused' AS INTEGER)) AS prev_refused_share,  -- tỷ lệ bị từ chối
    count(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Refused' AND DAYS_DECISION >= -365) AS prev_refused_12m,  -- số lần bị từ chối trong 12 tháng
    count(*) FILTER (WHERE DAYS_DECISION >= -365) AS prev_app_12m,  -- số hồ sơ trong 12 tháng
    max(DAYS_DECISION) AS prev_days_since_last_decision,  -- quyết định gần nhất (ngày, âm)
    min(DAYS_DECISION) AS prev_days_since_first_decision,  -- quyết định xa nhất (ngày, âm)
    avg(AMT_APPLICATION) AS prev_amt_application_mean,  -- số tiền xin vay trung bình
    avg(AMT_CREDIT) AS prev_amt_credit_mean,  -- số tiền được cấp trung bình
    max(AMT_CREDIT) AS prev_amt_credit_max,  -- khoản được cấp lớn nhất
    avg(AMT_APPLICATION / nullif(AMT_CREDIT, 0)) AS prev_application_credit_ratio,  -- số xin / số cấp trung bình
    avg(AMT_ANNUITY) AS prev_amt_annuity_mean,  -- kỳ trả trung bình
    max(AMT_ANNUITY) AS prev_amt_annuity_max,  -- kỳ trả lớn nhất
    avg(AMT_DOWN_PAYMENT) AS prev_down_payment_mean,  -- tiền trả trước trung bình
    avg(RATE_DOWN_PAYMENT) AS prev_down_payment_rate_mean,  -- tỷ lệ trả trước trung bình
    avg(CNT_PAYMENT) AS prev_cnt_payment_mean,  -- kỳ hạn trung bình
    max(CNT_PAYMENT) AS prev_cnt_payment_max,  -- kỳ hạn dài nhất
    avg(HOUR_APPR_PROCESS_START) AS prev_apply_hour_mean,  -- giờ nộp hồ sơ trung bình
    count(*) FILTER (WHERE NAME_CONTRACT_TYPE = 'Cash loans') AS prev_cash_loan_count,  -- số hồ sơ vay tiền mặt
    count(*) FILTER (WHERE NAME_CONTRACT_TYPE = 'Revolving loans') AS prev_revolving_count,  -- số hồ sơ tín dụng quay vòng
    count(*) FILTER (WHERE NAME_YIELD_GROUP = 'high') AS prev_high_yield_count,  -- số khoản lãi nhóm cao
    count(*) FILTER (WHERE NAME_CLIENT_TYPE = 'New') AS prev_new_client_count,  -- số lần là khách mới
    count(*) FILTER (WHERE CODE_REJECT_REASON IN ('SCO', 'SCOFR', 'LIMIT', 'HC')) AS prev_risk_reject_count,  -- số lần bị từ chối vì rủi ro
    max(CASE WHEN recency = 1 THEN CAST(NAME_CONTRACT_STATUS = 'Refused' AS INTEGER) END) AS prev_last_refused_flag,  -- hồ sơ gần nhất bị từ chối
    max(CASE WHEN recency = 1 THEN AMT_CREDIT END) AS prev_last_amt_credit,  -- số tiền cấp ở hồ sơ gần nhất
    max(termination) AS prev_days_last_termination,  -- lần tất toán gần nhất
    max(last_due) AS prev_days_last_due_max,  -- kỳ cuối xa nhất
    min(first_due) AS prev_days_first_due_min,  -- kỳ đầu sớm nhất
    avg(NFLAG_INSURED_ON_APPROVAL) AS prev_insured_share  -- tỷ lệ mua bảo hiểm
FROM prev
GROUP BY SK_ID_CURR
