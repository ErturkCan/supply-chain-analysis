import numpy as np
import pandas as pd
import pytest

from supply_chain import generators


def test_purchase_orders_are_deterministic():
    first = generators.purchase_orders(seed=7)
    second = generators.purchase_orders(seed=7)
    pd.testing.assert_frame_equal(first, second)
    assert not first.equals(generators.purchase_orders(seed=8))


def test_purchase_orders_shape_and_defects():
    frame = generators.purchase_orders(n_orders=300, seed=1)
    assert frame["po_id"].nunique() == 300
    # Resent snapshots make po_id non-unique in the raw extract.
    assert len(frame) > 300
    duplicated = frame[frame["po_id"].duplicated(keep=False)]
    assert (
        duplicated.groupby("po_id")["received_date"].apply(lambda s: s.isna().sum() == 1 and s.notna().sum() == 1).all()
    )
    assert (frame["supplier_id"] != frame["supplier_id"].str.strip().str.upper()).any()
    assert set(frame["supplier_id"].str.strip().str.upper()) <= set(generators.SUPPLIER_FACTORS)
    received = frame.dropna(subset=["received_date"])
    lead = pd.to_datetime(received["received_date"]) - pd.to_datetime(received["order_date"])
    assert (lead.dt.days >= 1).all()
    assert (pd.to_datetime(received["received_date"]) <= pd.Timestamp("2025-06-30")).all()


def test_scenario_curve_rejects_dates_before_2020():
    with pytest.raises(ValueError):
        generators.scenario_lead_time_weeks(["2019-12-31"])
    weeks = generators.scenario_lead_time_weeks(["2020-01-31", "2022-06-30"])
    np.testing.assert_allclose(weeks, [13.0, 52.0])


def test_end_demand_is_deterministic_and_shocked():
    demand = generators.end_consumer_demand(seed=3)
    np.testing.assert_array_equal(demand, generators.end_consumer_demand(seed=3))
    flat = generators.end_consumer_demand(seed=3, shocks=())
    np.testing.assert_allclose(demand[20:25] - flat[20:25], 30.0)
    np.testing.assert_allclose(demand[40:45] - flat[40:45], -20.0)
    np.testing.assert_array_equal(demand[:20], flat[:20])


def test_backlog_scenario_is_fixed():
    frame = generators.backlog_scenario()
    assert frame["year"].tolist() == list(range(2019, 2025))
    assert frame.loc[frame["year"] == 2022, "backlog_bn"].item() == 40.4
