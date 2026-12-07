"""The raw tables loaded by the SQL pipeline, built from the seeded generators."""

from supply_chain import bullwhip, generators


def raw_tables(seed=42):
    """Seeded synthetic inputs, keyed by raw table name.

    Only numpy and pandas are needed, so the same function feeds DuckDB
    locally and Spark on Databricks.
    """
    config = bullwhip.tier_config().astype({"amplification": "Float64", "initial_inventory": "Float64"})
    return {
        "raw_purchase_orders": generators.purchase_orders(seed=seed),
        "raw_tier_orders": bullwhip.simulate_chain(generators.end_consumer_demand(seed=seed)),
        "raw_tier_config": config,
        "raw_supplier_financials": generators.backlog_scenario(),
    }
