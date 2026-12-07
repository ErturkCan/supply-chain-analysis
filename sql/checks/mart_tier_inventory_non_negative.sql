-- On-hand stock and backorders are never negative and never both positive.
SELECT tier_level, period, on_hand, backorder
FROM mart_tier_inventory
WHERE on_hand < 0
    OR backorder < 0
    OR (on_hand > 0 AND backorder > 0)
    OR on_hand - backorder <> net_inventory
