import numpy as np
import pytest

from supply_chain import bullwhip
from supply_chain.bullwhip import Tier


def test_order_rule_by_hand():
    # t=2: mean(10, 20) = 15, last = 20, 15 + (15 - 20) * 2 = 5
    # t=3: mean(20, 40) = 30, last = 40, 30 + (30 - 40) * 2 = 10
    # t=4: mean(40, 10) = 25, last = 10, 25 + (25 - 10) * 2 = 55
    orders = bullwhip.order_rule([10, 20, 40, 10, 0], amplification=2.0, lead_time=2)
    np.testing.assert_allclose(orders, [0, 0, 5, 10, 55])


def test_order_rule_floors_at_zero_and_validates():
    orders = bullwhip.order_rule([0, 100, 0], amplification=5.0, lead_time=1)
    assert (orders >= 0).all()
    with pytest.raises(ValueError):
        bullwhip.order_rule([1, 2], amplification=1.0, lead_time=0)


def test_simulate_chain_rows_and_tier_zero():
    demand = np.linspace(90, 110, 12)
    orders = bullwhip.simulate_chain(demand)
    assert len(orders) == 12 * (len(bullwhip.DEFAULT_TIERS) + 1)
    np.testing.assert_allclose(orders.loc[orders["tier_level"] == 0, "order_qty"], demand)
    assert (orders["order_qty"] >= 0).all()


def test_warmup_removes_zero_start():
    demand = np.full(30, 100.0)
    orders = bullwhip.simulate_chain(demand)
    start = bullwhip.warmup_periods()
    assert start == 10
    steady = orders[orders["period"] >= start]
    # Constant demand passes through unchanged once every tier is warmed up.
    np.testing.assert_allclose(steady["order_qty"], 100.0)
    # One period earlier the most upstream tier still sees the zeros below it.
    supplier = orders[orders["tier_level"] == 4].set_index("period")["order_qty"]
    assert supplier.loc[start - 1] != pytest.approx(100.0)


def test_variance_ratios_relative_to_consumer():
    demand = np.array([1.0, 3.0, 1.0, 3.0])
    tiers = (Tier("Echo", 0.0, 1, 0.0),)
    orders = bullwhip.simulate_chain(demand, tiers)
    ratios = bullwhip.variance_ratios(orders, first_period=1)
    # Consumer periods 1..3: [3, 1, 3], var 8/9. Echo repeats last period: [1, 3, 1], var 8/9.
    assert ratios.loc[0] == 1.0
    assert ratios.loc[1] == pytest.approx(1.0)


def test_inventory_balance_by_hand():
    frame = bullwhip.inventory_balance(demand=[5, 5, 5, 5], orders=[5, 10, 0, 0], lead_time=2, initial_inventory=8)
    # receipts arrive two periods later: [0, 0, 5, 10]
    assert frame["receipt_qty"].tolist() == [0, 0, 5, 10]
    assert frame["net_inventory"].tolist() == [3, -2, -2, 3]
    assert frame["on_hand"].tolist() == [3, 0, 0, 3]
    assert frame["backorder"].tolist() == [0, 2, 2, 0]
    assert ((frame["on_hand"] >= 0) & (frame["backorder"] >= 0)).all()
