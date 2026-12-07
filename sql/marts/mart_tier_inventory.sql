-- Inventory balance per tier and period, assuming the upstream tier always
-- ships in full. A tier's demand is the orders of the tier below it, and its own
-- orders arrive lead_time periods later. Unmet demand is backordered, so
-- net_inventory can be negative while on_hand and backorder cannot.
WITH demand AS (
    SELECT
        c.tier_level,
        o.period,
        o.order_qty AS demand_qty
    FROM stg_tier_config AS c
    INNER JOIN stg_tier_orders AS o ON o.tier_level = c.tier_level - 1
    WHERE c.tier_level >= 1
),

receipts AS (
    SELECT
        o.tier_level,
        o.period + c.lead_time AS period,
        o.order_qty AS receipt_qty
    FROM stg_tier_orders AS o
    INNER JOIN stg_tier_config AS c ON o.tier_level = c.tier_level
    WHERE o.tier_level >= 1
),

balance AS (
    SELECT
        d.tier_level,
        d.period,
        d.demand_qty,
        COALESCE(r.receipt_qty, 0) AS receipt_qty,
        c.initial_inventory + SUM(COALESCE(r.receipt_qty, 0) - d.demand_qty) OVER (
            PARTITION BY d.tier_level
            ORDER BY d.period
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS net_inventory
    FROM demand AS d
    INNER JOIN stg_tier_config AS c ON d.tier_level = c.tier_level
    LEFT JOIN receipts AS r ON d.tier_level = r.tier_level AND d.period = r.period
)

SELECT
    b.tier_level,
    c.tier_name,
    b.period,
    b.demand_qty,
    b.receipt_qty,
    b.net_inventory,
    CASE WHEN b.net_inventory > 0 THEN b.net_inventory ELSE 0 END AS on_hand,
    CASE WHEN b.net_inventory < 0 THEN -b.net_inventory ELSE 0 END AS backorder
FROM balance AS b
INNER JOIN stg_tier_config AS c ON b.tier_level = c.tier_level
