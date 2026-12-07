-- Order variance per tier relative to end-consumer demand. Only periods after
-- every tier has a full ordering history are used: each tier starts with
-- lead_time zero periods and the zeros propagate upstream.
WITH warmup AS (
    SELECT SUM(lead_time) AS first_period
    FROM stg_tier_config
),

steady AS (
    SELECT
        o.tier_level,
        o.order_qty
    FROM stg_tier_orders AS o
    CROSS JOIN warmup AS w
    WHERE o.period >= w.first_period
),

tier_stats AS (
    SELECT
        tier_level,
        COUNT(*) AS periods,
        AVG(order_qty) AS mean_order_qty,
        VAR_POP(order_qty) AS order_variance
    FROM steady
    GROUP BY tier_level
),

consumer AS (
    SELECT order_variance AS consumer_variance
    FROM tier_stats
    WHERE tier_level = 0
)

SELECT
    s.tier_level,
    c.tier_name,
    s.periods,
    s.mean_order_qty,
    s.order_variance,
    s.order_variance / consumer.consumer_variance AS variance_ratio,
    s.order_variance / LAG(s.order_variance) OVER (ORDER BY s.tier_level) AS ratio_to_downstream_tier
FROM tier_stats AS s
INNER JOIN stg_tier_config AS c ON s.tier_level = c.tier_level
CROSS JOIN consumer
