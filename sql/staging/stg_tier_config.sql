-- One row per tier. Level 0 is the end consumer and has no ordering parameters.
SELECT
    CAST(tier_level AS INT) AS tier_level,
    tier_name,
    CAST(lead_time AS INT) AS lead_time,
    CAST(amplification AS DOUBLE) AS amplification,
    CAST(initial_inventory AS DOUBLE) AS initial_inventory
FROM raw_tier_config
