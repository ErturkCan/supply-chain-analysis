-- One inventory row per tier (excluding the consumer) and period.
SELECT tier_level, COUNT(*) AS periods
FROM mart_tier_inventory
GROUP BY tier_level
HAVING COUNT(*) <> (SELECT COUNT(DISTINCT period) FROM stg_tier_orders)
UNION ALL
SELECT -1 AS tier_level, COUNT(DISTINCT tier_level) AS periods
FROM mart_tier_inventory
HAVING COUNT(DISTINCT tier_level) <> (SELECT COUNT(*) - 1 FROM stg_tier_config)
