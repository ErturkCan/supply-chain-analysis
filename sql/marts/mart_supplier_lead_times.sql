-- Lead-time statistics per supplier. Open orders count towards orders and
-- open_orders but not towards the lead-time statistics.
SELECT
    supplier_id,
    COUNT(*) AS orders,
    COUNT(received_date) AS received_orders,
    COUNT(CASE WHEN is_open THEN 1 END) AS open_orders,
    MAX(promised_days) AS promised_days,
    AVG(lead_time_days) AS avg_lead_time_days,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY lead_time_days) AS p50_lead_time_days,
    PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY lead_time_days) AS p90_lead_time_days,
    MIN(lead_time_days) AS min_lead_time_days,
    MAX(lead_time_days) AS max_lead_time_days,
    STDDEV_SAMP(lead_time_days) AS stddev_lead_time_days,
    AVG(
        CASE
            WHEN is_open THEN NULL
            WHEN lead_time_days <= promised_days THEN 1
            ELSE 0
        END
    ) AS on_time_rate
FROM stg_purchase_orders
GROUP BY supplier_id
