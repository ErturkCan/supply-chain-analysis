"""A toy multi-tier ordering rule and the measures used to inspect it."""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Tier:
    name: str
    amplification: float
    lead_time: int
    initial_inventory: float


DEFAULT_TIERS = (
    Tier("Retailer", 1.3, 1, 200.0),
    Tier("Distributor", 1.6, 2, 300.0),
    Tier("Manufacturer", 2.0, 3, 400.0),
    Tier("Supplier", 2.5, 4, 500.0),
)


def order_rule(incoming, amplification, lead_time):
    """Orders a tier places, given the orders it receives from the tier below.

    For each period ``t >= lead_time`` the tier averages the last ``lead_time``
    incoming orders and adds ``amplification * (average - incoming[t - 1])``.
    Orders are floored at zero. Periods before ``lead_time`` are zero.
    """
    if not isinstance(lead_time, int) or lead_time < 1:
        raise ValueError("lead_time must be a positive integer")
    incoming = np.asarray(incoming, dtype=float)
    orders = np.zeros(len(incoming))
    for t in range(lead_time, len(incoming)):
        observed = incoming[t - lead_time : t].mean()
        orders[t] = max(0.0, observed + (observed - incoming[t - 1]) * amplification)
    return orders


def simulate_chain(end_demand, tiers=DEFAULT_TIERS):
    """Pass end demand up the chain. Returns a long frame of orders per tier.

    Tier level 0 is the end consumer, whose orders are the demand itself.
    """
    series = [np.asarray(end_demand, dtype=float)]
    for tier in tiers:
        series.append(order_rule(series[-1], tier.amplification, tier.lead_time))
    frames = [
        pd.DataFrame({"period": np.arange(len(values)), "tier_level": level, "order_qty": values})
        for level, values in enumerate(series)
    ]
    return pd.concat(frames, ignore_index=True)


def tier_config(tiers=DEFAULT_TIERS):
    """One row per tier, including the consumer at level 0."""
    rows = [
        {"tier_level": 0, "tier_name": "Consumer", "lead_time": 0, "amplification": None, "initial_inventory": None}
    ]
    for level, tier in enumerate(tiers, start=1):
        rows.append(
            {
                "tier_level": level,
                "tier_name": tier.name,
                "lead_time": tier.lead_time,
                "amplification": tier.amplification,
                "initial_inventory": tier.initial_inventory,
            }
        )
    return pd.DataFrame(rows)


def warmup_periods(tiers=DEFAULT_TIERS):
    """First period from which every tier's orders are free of the zero start.

    A tier's first ``lead_time`` periods are zero, and the zeros propagate up
    the chain, so the most upstream tier is clean only after the sum of all
    lead times.
    """
    return sum(tier.lead_time for tier in tiers)


def variance_ratios(orders, first_period=0):
    """Population variance of each tier's orders divided by end-demand variance.

    ``orders`` is the long frame from :func:`simulate_chain`. Only periods at
    or after ``first_period`` are used.
    """
    window = orders[orders["period"] >= first_period]
    variances = window.groupby("tier_level")["order_qty"].var(ddof=0)
    return variances / variances.loc[0]


def inventory_balance(demand, orders, lead_time, initial_inventory):
    """Net inventory of one tier when its upstream always ships in full.

    Orders placed in period ``t`` arrive in period ``t + lead_time``. Unmet
    demand is backordered, so ``net_inventory`` can go below zero; ``on_hand``
    and ``backorder`` split it into its non-negative parts.
    """
    demand = np.asarray(demand, dtype=float)
    orders = np.asarray(orders, dtype=float)
    receipts = np.zeros(len(demand))
    receipts[lead_time:] = orders[: len(demand) - lead_time]
    net = initial_inventory + np.cumsum(receipts - demand)
    return pd.DataFrame(
        {
            "period": np.arange(len(demand)),
            "demand_qty": demand,
            "receipt_qty": receipts,
            "net_inventory": net,
            "on_hand": np.maximum(net, 0.0),
            "backorder": np.maximum(-net, 0.0),
        }
    )
