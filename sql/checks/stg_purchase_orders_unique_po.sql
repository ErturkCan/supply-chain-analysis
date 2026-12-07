-- Staging must keep exactly one snapshot per purchase order.
SELECT po_id, COUNT(*) AS snapshots
FROM stg_purchase_orders
GROUP BY po_id
HAVING COUNT(*) > 1
