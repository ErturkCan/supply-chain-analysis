# Databricks notebook source
# MAGIC %md
# MAGIC # 03 Marts
# MAGIC
# MAGIC Mart tables built from the staging views, the same SQL as `sql/marts/`. After the marts come the data checks from `sql/checks/` and a PySpark DataFrame version of the supplier lead-time mart, reconciled against the SQL version.

# COMMAND ----------

dbutils.widgets.text("schema", "workspace.supply_chain", "Target schema")
schema = dbutils.widgets.get("schema")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")
spark.sql(f"USE {schema}")

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Backlog and bookings ratios per year. Implied bookings are revenue plus the
# MAGIC -- change in backlog, which ignores cancellations. The first year has none.
# MAGIC CREATE OR REPLACE TABLE mart_backlog_ratios AS
# MAGIC SELECT
# MAGIC     fiscal_year,
# MAGIC     revenue_bn,
# MAGIC     backlog_bn,
# MAGIC     backlog_bn / revenue_bn AS backlog_to_revenue,
# MAGIC     12 * (backlog_bn / revenue_bn) AS backlog_months,
# MAGIC     revenue_bn + backlog_bn - LAG(backlog_bn) OVER (ORDER BY fiscal_year) AS implied_bookings_bn,
# MAGIC     (revenue_bn + backlog_bn - LAG(backlog_bn) OVER (ORDER BY fiscal_year)) / revenue_bn AS book_to_bill,
# MAGIC     revenue_bn / LAG(revenue_bn) OVER (ORDER BY fiscal_year) - 1 AS revenue_growth,
# MAGIC     CAST(advanced_units AS DOUBLE) / (advanced_units + standard_units) AS advanced_unit_share
# MAGIC FROM stg_supplier_financials

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Order variance per tier relative to end-consumer demand. Only periods after
# MAGIC -- every tier has a full ordering history are used: each tier starts with
# MAGIC -- lead_time zero periods and the zeros propagate upstream.
# MAGIC CREATE OR REPLACE TABLE mart_bullwhip_variance AS
# MAGIC WITH warmup AS (
# MAGIC     SELECT SUM(lead_time) AS first_period
# MAGIC     FROM stg_tier_config
# MAGIC ),
# MAGIC
# MAGIC steady AS (
# MAGIC     SELECT
# MAGIC         o.tier_level,
# MAGIC         o.order_qty
# MAGIC     FROM stg_tier_orders AS o
# MAGIC     CROSS JOIN warmup AS w
# MAGIC     WHERE o.period >= w.first_period
# MAGIC ),
# MAGIC
# MAGIC tier_stats AS (
# MAGIC     SELECT
# MAGIC         tier_level,
# MAGIC         COUNT(*) AS periods,
# MAGIC         AVG(order_qty) AS mean_order_qty,
# MAGIC         VAR_POP(order_qty) AS order_variance
# MAGIC     FROM steady
# MAGIC     GROUP BY tier_level
# MAGIC ),
# MAGIC
# MAGIC consumer AS (
# MAGIC     SELECT order_variance AS consumer_variance
# MAGIC     FROM tier_stats
# MAGIC     WHERE tier_level = 0
# MAGIC )
# MAGIC
# MAGIC SELECT
# MAGIC     s.tier_level,
# MAGIC     c.tier_name,
# MAGIC     s.periods,
# MAGIC     s.mean_order_qty,
# MAGIC     s.order_variance,
# MAGIC     s.order_variance / consumer.consumer_variance AS variance_ratio,
# MAGIC     s.order_variance / LAG(s.order_variance) OVER (ORDER BY s.tier_level) AS ratio_to_downstream_tier
# MAGIC FROM tier_stats AS s
# MAGIC INNER JOIN stg_tier_config AS c ON s.tier_level = c.tier_level
# MAGIC CROSS JOIN consumer

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Orders by supplier and order month. Recent months look faster than they
# MAGIC -- are: their slow orders are still open and have no lead time yet.
# MAGIC CREATE OR REPLACE TABLE mart_monthly_lead_times AS
# MAGIC SELECT
# MAGIC     supplier_id,
# MAGIC     CAST(DATE_TRUNC('MONTH', order_date) AS DATE) AS order_month,
# MAGIC     COUNT(*) AS orders_placed,
# MAGIC     COUNT(CASE WHEN is_open THEN 1 END) AS open_orders,
# MAGIC     AVG(lead_time_days) AS avg_lead_time_days,
# MAGIC     MAX(lead_time_days) AS max_lead_time_days
# MAGIC FROM stg_purchase_orders
# MAGIC GROUP BY supplier_id, CAST(DATE_TRUNC('MONTH', order_date) AS DATE)

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Lead-time statistics per supplier. Open orders count towards orders and
# MAGIC -- open_orders but not towards the lead-time statistics.
# MAGIC CREATE OR REPLACE TABLE mart_supplier_lead_times AS
# MAGIC SELECT
# MAGIC     supplier_id,
# MAGIC     COUNT(*) AS orders,
# MAGIC     COUNT(received_date) AS received_orders,
# MAGIC     COUNT(CASE WHEN is_open THEN 1 END) AS open_orders,
# MAGIC     MAX(promised_days) AS promised_days,
# MAGIC     AVG(lead_time_days) AS avg_lead_time_days,
# MAGIC     PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY lead_time_days) AS p50_lead_time_days,
# MAGIC     PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY lead_time_days) AS p90_lead_time_days,
# MAGIC     MIN(lead_time_days) AS min_lead_time_days,
# MAGIC     MAX(lead_time_days) AS max_lead_time_days,
# MAGIC     STDDEV_SAMP(lead_time_days) AS stddev_lead_time_days,
# MAGIC     AVG(
# MAGIC         CASE
# MAGIC             WHEN is_open THEN NULL
# MAGIC             WHEN lead_time_days <= promised_days THEN 1
# MAGIC             ELSE 0
# MAGIC         END
# MAGIC     ) AS on_time_rate
# MAGIC FROM stg_purchase_orders
# MAGIC GROUP BY supplier_id

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Inventory balance per tier and period, assuming the upstream tier always
# MAGIC -- ships in full. A tier's demand is the orders of the tier below it, and its own
# MAGIC -- orders arrive lead_time periods later. Unmet demand is backordered, so
# MAGIC -- net_inventory can be negative while on_hand and backorder cannot.
# MAGIC CREATE OR REPLACE TABLE mart_tier_inventory AS
# MAGIC WITH demand AS (
# MAGIC     SELECT
# MAGIC         c.tier_level,
# MAGIC         o.period,
# MAGIC         o.order_qty AS demand_qty
# MAGIC     FROM stg_tier_config AS c
# MAGIC     INNER JOIN stg_tier_orders AS o ON o.tier_level = c.tier_level - 1
# MAGIC     WHERE c.tier_level >= 1
# MAGIC ),
# MAGIC
# MAGIC receipts AS (
# MAGIC     SELECT
# MAGIC         o.tier_level,
# MAGIC         o.period + c.lead_time AS period,
# MAGIC         o.order_qty AS receipt_qty
# MAGIC     FROM stg_tier_orders AS o
# MAGIC     INNER JOIN stg_tier_config AS c ON o.tier_level = c.tier_level
# MAGIC     WHERE o.tier_level >= 1
# MAGIC ),
# MAGIC
# MAGIC balance AS (
# MAGIC     SELECT
# MAGIC         d.tier_level,
# MAGIC         d.period,
# MAGIC         d.demand_qty,
# MAGIC         COALESCE(r.receipt_qty, 0) AS receipt_qty,
# MAGIC         c.initial_inventory + SUM(COALESCE(r.receipt_qty, 0) - d.demand_qty) OVER (
# MAGIC             PARTITION BY d.tier_level
# MAGIC             ORDER BY d.period
# MAGIC             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
# MAGIC         ) AS net_inventory
# MAGIC     FROM demand AS d
# MAGIC     INNER JOIN stg_tier_config AS c ON d.tier_level = c.tier_level
# MAGIC     LEFT JOIN receipts AS r ON d.tier_level = r.tier_level AND d.period = r.period
# MAGIC )
# MAGIC
# MAGIC SELECT
# MAGIC     b.tier_level,
# MAGIC     c.tier_name,
# MAGIC     b.period,
# MAGIC     b.demand_qty,
# MAGIC     b.receipt_qty,
# MAGIC     b.net_inventory,
# MAGIC     CASE WHEN b.net_inventory > 0 THEN b.net_inventory ELSE 0 END AS on_hand,
# MAGIC     CASE WHEN b.net_inventory < 0 THEN -b.net_inventory ELSE 0 END AS backorder
# MAGIC FROM balance AS b
# MAGIC INNER JOIN stg_tier_config AS c ON b.tier_level = c.tier_level

# COMMAND ----------

# MAGIC %md
# MAGIC ## Data checks
# MAGIC
# MAGIC Each query returns the rows that break a rule, so every count should be zero.

# COMMAND ----------

checks = {
    "mart_supplier_lead_times_reconciles": """
-- Every distinct raw purchase order lands in exactly one supplier row.
SELECT m.orders, r.orders AS raw_orders
FROM (SELECT SUM(orders) AS orders FROM mart_supplier_lead_times) AS m
CROSS JOIN (SELECT COUNT(DISTINCT po_id) AS orders FROM raw_purchase_orders) AS r
WHERE m.orders <> r.orders
""",
    "mart_tier_inventory_non_negative": """
-- On-hand stock and backorders are never negative and never both positive.
SELECT tier_level, period, on_hand, backorder
FROM mart_tier_inventory
WHERE on_hand < 0
    OR backorder < 0
    OR (on_hand > 0 AND backorder > 0)
    OR on_hand - backorder <> net_inventory
""",
    "mart_tier_inventory_row_count": """
-- One inventory row per tier (excluding the consumer) and period.
SELECT tier_level, COUNT(*) AS periods
FROM mart_tier_inventory
GROUP BY tier_level
HAVING COUNT(*) <> (SELECT COUNT(DISTINCT period) FROM stg_tier_orders)
UNION ALL
SELECT -1 AS tier_level, COUNT(DISTINCT tier_level) AS periods
FROM mart_tier_inventory
HAVING COUNT(DISTINCT tier_level) <> (SELECT COUNT(*) - 1 FROM stg_tier_config)
""",
    "stg_purchase_orders_lead_time": """
-- Received orders take at least one day, and open orders have no lead time.
SELECT po_id, is_open, lead_time_days
FROM stg_purchase_orders
WHERE (is_open AND lead_time_days IS NOT NULL)
    OR (NOT is_open AND (lead_time_days IS NULL OR lead_time_days < 1))
""",
    "stg_purchase_orders_unique_po": """
-- Staging must keep exactly one snapshot per purchase order.
SELECT po_id, COUNT(*) AS snapshots
FROM stg_purchase_orders
GROUP BY po_id
HAVING COUNT(*) > 1
""",
}

failures = {name: spark.sql(query).count() for name, query in checks.items()}
print(failures)
assert not any(failures.values()), f"Failed checks: {failures}"

# COMMAND ----------

# MAGIC %md
# MAGIC ## The supplier lead-time mart with the DataFrame API
# MAGIC
# MAGIC The same aggregation as `mart_supplier_lead_times`, written with PySpark functions, then compared column by column with the SQL table.

# COMMAND ----------

from pyspark.sql import functions as F

lead_times_df = (
    spark.table("stg_purchase_orders")
    .groupBy("supplier_id")
    .agg(
        F.count("*").alias("orders"),
        F.count("received_date").alias("received_orders"),
        F.count(F.when(F.col("is_open"), 1)).alias("open_orders"),
        F.max("promised_days").alias("promised_days"),
        F.avg("lead_time_days").alias("avg_lead_time_days"),
        F.percentile("lead_time_days", 0.5).alias("p50_lead_time_days"),
        F.percentile("lead_time_days", 0.9).alias("p90_lead_time_days"),
        F.min("lead_time_days").alias("min_lead_time_days"),
        F.max("lead_time_days").alias("max_lead_time_days"),
        F.stddev_samp("lead_time_days").alias("stddev_lead_time_days"),
        F.avg(
            F.when(F.col("is_open"), F.lit(None))
            .when(F.col("lead_time_days") <= F.col("promised_days"), 1)
            .otherwise(0)
        ).alias("on_time_rate"),
    )
)

sql_df = spark.table("mart_supplier_lead_times")
metrics = [c for c in sql_df.columns if c != "supplier_id"]
joined = sql_df.alias("s").join(lead_times_df.alias("d"), "supplier_id", "full_outer")


def mismatches(column):
    s, d = F.col(f"s.{column}"), F.col(f"d.{column}")
    differs = s.isNull() | d.isNull() | (F.abs(s - d) > 1e-9)
    return F.sum(F.when(s.eqNullSafe(d), 0).when(differs, 1).otherwise(0)).alias(column)


result = joined.select(*[mismatches(c) for c in metrics]).first().asDict()
print(result)
assert joined.count() == sql_df.count() == lead_times_df.count()
assert not any(result.values()), f"DataFrame and SQL versions differ: {result}"

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM mart_supplier_lead_times ORDER BY supplier_id

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM mart_bullwhip_variance ORDER BY tier_level
