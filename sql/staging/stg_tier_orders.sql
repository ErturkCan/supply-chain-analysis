-- Orders placed by each tier per period. Level 0 holds end-consumer demand.
SELECT
    CAST(tier_level AS INT) AS tier_level,
    CAST(period AS INT) AS period,
    CAST(order_qty AS DOUBLE) AS order_qty
FROM raw_tier_orders
