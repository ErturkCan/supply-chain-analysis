-- One row per purchase order: the latest snapshot, a clean supplier ID and typed dates.
-- Lead time is NULL while an order is still open.
WITH ranked AS (
    SELECT
        po_id,
        UPPER(TRIM(supplier_id)) AS supplier_id,
        CAST(order_date AS DATE) AS order_date,
        CAST(received_date AS DATE) AS received_date,
        CAST(promised_days AS INT) AS promised_days,
        CAST(quantity AS INT) AS quantity,
        ROW_NUMBER() OVER (
            PARTITION BY po_id
            ORDER BY CAST(ingested_at AS TIMESTAMP) DESC
        ) AS snapshot_rank
    FROM raw_purchase_orders
)

SELECT
    po_id,
    supplier_id,
    order_date,
    received_date,
    promised_days,
    quantity,
    received_date IS NULL AS is_open,
    datediff(received_date, order_date) AS lead_time_days
FROM ranked
WHERE snapshot_rank = 1
