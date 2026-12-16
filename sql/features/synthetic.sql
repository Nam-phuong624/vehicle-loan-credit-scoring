-- Biến từ lớp mô phỏng lúc nộp đơn (SIMULATED). Không đọc bảng kết cục.
SELECT
    c.SK_ID_CURR,
    c.region_code AS syn_region_code,  -- vùng kinh tế - xã hội (mô phỏng)
    c.urban_flag AS syn_urban_flag,  -- thành thị (mô phỏng)
    c.income_vnd_month AS syn_income_vnd_month,  -- thu nhập VND/tháng (mô phỏng, giữ hạng thu nhập thật)
    v.collateral_type AS syn_collateral_type,  -- loại tài sản bảo đảm (mô phỏng)
    v.vehicle_segment AS syn_vehicle_segment,  -- phân khúc xe (mô phỏng)
    v.vehicle_age_years AS syn_vehicle_age_years,  -- tuổi xe (mô phỏng)
    v.new_price_vnd AS syn_new_price_vnd,  -- giá xe mới (mô phỏng)
    v.market_value_vnd AS syn_market_value_vnd,  -- giá trị thị trường xe (mô phỏng)
    l.principal_vnd AS syn_principal_vnd,  -- số tiền vay cầm cố (mô phỏng)
    l.term_months AS syn_term_months,  -- kỳ hạn (mô phỏng)
    l.ltv AS syn_ltv,  -- số tiền vay / giá trị xe (mô phỏng)
    l.apr_effective AS syn_apr_effective,  -- lãi suất thực tế năm (mô phỏng)
    l.principal_vnd / l.term_months / c.income_vnd_month AS syn_installment_income_ratio  -- gốc mỗi kỳ / thu nhập (mô phỏng)
FROM read_parquet('{syn_dir}/syn_customer_vn.parquet') c
JOIN read_parquet('{syn_dir}/syn_collateral.parquet') v USING (SK_ID_CURR)
JOIN read_parquet('{syn_dir}/syn_loan.parquet') l USING (SK_ID_CURR)
