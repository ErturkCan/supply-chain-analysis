-- Received orders take at least one day, and open orders have no lead time.
SELECT po_id, is_open, lead_time_days
FROM stg_purchase_orders
WHERE (is_open AND lead_time_days IS NOT NULL)
    OR (NOT is_open AND (lead_time_days IS NULL OR lead_time_days < 1))
