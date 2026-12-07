-- Every distinct raw purchase order lands in exactly one supplier row.
SELECT m.orders, r.orders AS raw_orders
FROM (SELECT SUM(orders) AS orders FROM mart_supplier_lead_times) AS m
CROSS JOIN (SELECT COUNT(DISTINCT po_id) AS orders FROM raw_purchase_orders) AS r
WHERE m.orders <> r.orders
