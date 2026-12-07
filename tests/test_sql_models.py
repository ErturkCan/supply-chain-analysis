import math

import numpy as np
import pandas as pd
import pytest

from pipeline import run
from supply_chain import bullwhip, generators
from supply_chain.backlog import backlog_ratios
from supply_chain.raw import raw_tables


def query(con, sql):
    return con.execute(sql).df()


@pytest.fixture
def tiny_con(tiny_raw):
    con = run.connect()
    run.build(con, tiny_raw)
    yield con
    con.close()


@pytest.fixture(scope="module")
def full_con():
    con = run.connect()
    run.build(con, raw_tables(seed=42))
    yield con
    con.close()


def test_models_are_discovered_in_layer_order():
    names = [(m.layer, m.name) for m in run.load_models()]
    assert names[0][0] == "staging" and names[-1][0] == "marts"
    assert {name for _, name in names} >= {
        "stg_purchase_orders",
        "mart_supplier_lead_times",
        "mart_monthly_lead_times",
        "mart_bullwhip_variance",
        "mart_tier_inventory",
        "mart_backlog_ratios",
    }


def test_stg_purchase_orders_dedupes_and_cleans(tiny_con):
    stg = query(tiny_con, "SELECT * FROM stg_purchase_orders ORDER BY po_id")
    assert stg["po_id"].tolist() == ["PO-1", "PO-2", "PO-3", "PO-4"]
    assert stg["supplier_id"].tolist() == ["SUP-A", "SUP-A", "SUP-B", "SUP-B"]
    assert stg["is_open"].tolist() == [False, False, True, False]
    assert stg.loc[stg["po_id"] != "PO-3", "lead_time_days"].tolist() == [10, 20, 5]
    assert pd.isna(stg.loc[stg["po_id"] == "PO-3", "lead_time_days"].item())


def test_mart_supplier_lead_times_exact(tiny_con):
    mart = query(tiny_con, "SELECT * FROM mart_supplier_lead_times ORDER BY supplier_id").set_index("supplier_id")
    a, b = mart.loc["SUP-A"], mart.loc["SUP-B"]
    # SUP-A: lead times 10 and 20 days, promised 12.
    assert (a["orders"], a["received_orders"], a["open_orders"]) == (2, 2, 0)
    assert a["avg_lead_time_days"] == 15.0
    assert a["p50_lead_time_days"] == 15.0
    assert a["p90_lead_time_days"] == pytest.approx(19.0)  # 10 + 0.9 * (20 - 10)
    assert (a["min_lead_time_days"], a["max_lead_time_days"]) == (10, 20)
    assert a["stddev_lead_time_days"] == pytest.approx(math.sqrt(50))
    assert a["on_time_rate"] == 0.5
    # SUP-B: one open order, one received in 5 days against 7 promised.
    assert (b["orders"], b["received_orders"], b["open_orders"]) == (2, 1, 1)
    assert b["avg_lead_time_days"] == 5.0
    assert b["p90_lead_time_days"] == 5.0
    assert pd.isna(b["stddev_lead_time_days"])
    assert b["on_time_rate"] == 1.0


def test_mart_monthly_lead_times_exact(tiny_con):
    mart = query(tiny_con, "SELECT * FROM mart_monthly_lead_times ORDER BY supplier_id, order_month")
    assert mart["order_month"].astype(str).tolist() == ["2024-01-01", "2024-02-01"]
    assert mart["orders_placed"].tolist() == [2, 2]
    assert mart["open_orders"].tolist() == [0, 1]
    assert mart["avg_lead_time_days"].tolist() == [15.0, 5.0]


def test_mart_bullwhip_variance_exact(tiny_con):
    mart = query(tiny_con, "SELECT * FROM mart_bullwhip_variance ORDER BY tier_level")
    # Warm-up is 1 + 2 = 3 periods, so periods 3 and 4 remain:
    # consumer [8, 4] var 4, retailer [2, 10] var 16, wholesaler [0, 12] var 36.
    assert mart["periods"].tolist() == [2, 2, 2]
    assert mart["order_variance"].tolist() == [4.0, 16.0, 36.0]
    assert mart["variance_ratio"].tolist() == [1.0, 4.0, 9.0]
    assert pd.isna(mart.loc[0, "ratio_to_downstream_tier"])
    assert mart["ratio_to_downstream_tier"].tolist()[1:] == [4.0, 2.25]


def test_mart_tier_inventory_exact(tiny_con):
    mart = query(tiny_con, "SELECT * FROM mart_tier_inventory ORDER BY tier_level, period")
    retailer = mart[mart["tier_level"] == 1]
    # Demand [4, 8, 4, 8, 4]; own orders [0, 2, 10, 2, 10] arrive one period later; start with 12.
    assert retailer["receipt_qty"].tolist() == [0, 0, 2, 10, 2]
    assert retailer["net_inventory"].tolist() == [8, 0, -2, 0, -2]
    assert retailer["on_hand"].tolist() == [8, 0, 0, 0, 0]
    assert retailer["backorder"].tolist() == [0, 0, 2, 0, 2]
    wholesaler = mart[mart["tier_level"] == 2]
    # Demand is the retailer's orders; its only order arrives after the horizon.
    assert wholesaler["receipt_qty"].tolist() == [0, 0, 0, 0, 0]
    assert wholesaler["net_inventory"].tolist() == [5, 3, -7, -9, -19]
    assert wholesaler["backorder"].tolist() == [0, 0, 7, 9, 19]


def test_mart_backlog_ratios_exact(tiny_con):
    mart = query(tiny_con, "SELECT * FROM mart_backlog_ratios ORDER BY fiscal_year")
    assert mart["fiscal_year"].tolist() == [2020, 2021]
    assert mart["backlog_to_revenue"].tolist() == [1.5, 1.5]
    assert mart["backlog_months"].tolist() == [18.0, 18.0]
    assert pd.isna(mart.loc[0, "implied_bookings_bn"])
    assert mart.loc[1, "implied_bookings_bn"] == 15.0
    assert mart.loc[1, "book_to_bill"] == 1.25
    assert mart.loc[1, "revenue_growth"] == pytest.approx(0.2)
    assert mart["advanced_unit_share"].tolist() == [0.25, 0.25]


def test_checks_pass_on_tiny_and_full_data(tiny_con, full_con):
    assert not any(run.run_checks(tiny_con).values())
    assert not any(run.run_checks(full_con).values())


def test_checks_catch_violations(tiny_con):
    tiny_con.execute("INSERT INTO stg_purchase_orders SELECT * FROM stg_purchase_orders WHERE po_id = 'PO-1'")
    tiny_con.execute("UPDATE mart_tier_inventory SET on_hand = -1 WHERE tier_level = 1 AND period = 0")
    tiny_con.execute("DELETE FROM mart_tier_inventory WHERE tier_level = 2 AND period = 4")
    results = run.run_checks(tiny_con)
    assert results["stg_purchase_orders_unique_po"] == 1
    assert results["mart_tier_inventory_non_negative"] == 1
    assert results["mart_tier_inventory_row_count"] == 1


def test_full_row_counts(full_con):
    assert full_con.execute("SELECT COUNT(*) FROM stg_purchase_orders").fetchall()[0][0] == 1200
    assert full_con.execute("SELECT COUNT(*) FROM mart_supplier_lead_times").fetchall()[0][0] == len(
        generators.SUPPLIER_FACTORS
    )
    periods = len(generators.end_consumer_demand())
    tiers = len(bullwhip.DEFAULT_TIERS)
    assert full_con.execute("SELECT COUNT(*) FROM mart_tier_inventory").fetchall()[0][0] == periods * tiers


def test_full_marts_match_python_package(full_con):
    demand = generators.end_consumer_demand(seed=42)
    orders = bullwhip.simulate_chain(demand)

    variance = query(full_con, "SELECT tier_level, variance_ratio FROM mart_bullwhip_variance ORDER BY tier_level")
    expected = bullwhip.variance_ratios(orders, bullwhip.warmup_periods())
    np.testing.assert_allclose(variance["variance_ratio"], expected.to_numpy(), rtol=1e-12)

    inventory = query(full_con, "SELECT * FROM mart_tier_inventory ORDER BY tier_level, period")
    for level, tier in enumerate(bullwhip.DEFAULT_TIERS, start=1):
        series = orders.pivot(index="period", columns="tier_level", values="order_qty")
        python = bullwhip.inventory_balance(series[level - 1], series[level], tier.lead_time, tier.initial_inventory)
        sql = inventory[inventory["tier_level"] == level].reset_index(drop=True)
        for column in ("receipt_qty", "net_inventory", "on_hand", "backorder"):
            np.testing.assert_allclose(sql[column], python[column], rtol=1e-9, atol=1e-9)

    ratios = query(full_con, "SELECT * FROM mart_backlog_ratios ORDER BY fiscal_year")
    python = backlog_ratios(generators.backlog_scenario())
    for column in ("backlog_to_revenue", "book_to_bill", "revenue_growth", "advanced_unit_share"):
        np.testing.assert_allclose(ratios[column], python[column], rtol=1e-12, equal_nan=True)


def test_full_lead_times_match_pandas(full_con):
    raw = generators.purchase_orders(seed=42)
    latest = raw.sort_values("ingested_at").drop_duplicates("po_id", keep="last").copy()
    latest["supplier_id"] = latest["supplier_id"].str.strip().str.upper()
    lead = (pd.to_datetime(latest["received_date"]) - pd.to_datetime(latest["order_date"])).dt.days
    expected = lead.groupby(latest["supplier_id"]).agg(["mean", "median", "max"])
    mart = query(full_con, "SELECT * FROM mart_supplier_lead_times ORDER BY supplier_id").set_index("supplier_id")
    np.testing.assert_allclose(mart["avg_lead_time_days"], expected["mean"])
    np.testing.assert_allclose(mart["p50_lead_time_days"], expected["median"])
    np.testing.assert_allclose(mart["max_lead_time_days"], expected["max"])


def test_cli_builds_a_database_file(tmp_path, capsys):
    database = tmp_path / "warehouse.duckdb"
    assert run.main(["--database", str(database), "--export-dir", str(tmp_path / "marts")]) == 0
    assert database.exists()
    assert (tmp_path / "marts" / "mart_tier_inventory.csv").exists()
    assert "FAIL" not in capsys.readouterr().out
