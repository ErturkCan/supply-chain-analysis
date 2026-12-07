-- Orders by supplier and order month. Recent months look faster than they
-- are: their slow orders are still open and have no lead time yet.
SELECT
    supplier_id,
    CAST(DATE_TRUNC('MONTH', order_date) AS DATE) AS order_month,
    COUNT(*) AS orders_placed,
    COUNT(CASE WHEN is_open THEN 1 END) AS open_orders,
    AVG(lead_time_days) AS avg_lead_time_days,
    MAX(lead_time_days) AS max_lead_time_days
FROM stg_purchase_orders
GROUP BY supplier_id, CAST(DATE_TRUNC('MONTH', order_date) AS DATE)
