"""Seeded synthetic inputs for the notebooks and the SQL pipeline.

Every function returns the same values for the same arguments. None of the
values are measurements or company data.
"""

import numpy as np
import pandas as pd

# Lead-time multiplier per fictional supplier, relative to the scenario curve.
SUPPLIER_FACTORS = {
    "SUP-01": 0.80,
    "SUP-02": 0.95,
    "SUP-03": 1.00,
    "SUP-04": 1.15,
    "SUP-05": 1.30,
}

# Quoted lead time in weeks before the factor is applied.
QUOTED_WEEKS = 16


def scenario_lead_time_weeks(dates):
    """Piecewise lead-time curve in weeks for dates from January 2020 onwards.

    The shape (a rise through 2021, a 2022 plateau and a 2023 recovery) is a
    chosen scenario, not a reconstruction of industry data.
    """
    dates = pd.DatetimeIndex(pd.to_datetime(dates))
    if (dates.year < 2020).any():
        raise ValueError("The scenario starts in January 2020")
    i = (dates.year - 2020) * 12 + dates.month - 1
    year = dates.year
    month = dates.month
    weeks = np.select(
        [year == 2020, year == 2021, year == 2022, year == 2023],
        [
            13 + i * 0.3,
            18 + (i - 12) * 2.8,
            52 - np.abs(month - 6) * 0.8,
            np.maximum(16, 38 - (i - 36) * 1.8),
        ],
        default=16 + np.sin(i * 0.3) * 1.2,
    )
    return weeks.astype(float)


def purchase_orders(n_orders=1200, start="2020-01-01", end="2025-06-30", seed=42, resend_share=0.1, messy_id_share=0.1):
    """Raw purchase-order snapshots as an extract from an ordering system might land.

    One row per snapshot, with three deliberate data problems for the staging
    layer to handle:

    - some received orders also have an earlier snapshot taken while they were
      still open, so ``po_id`` is not unique;
    - some supplier IDs have stray whitespace and lower case;
    - dates are ISO strings, and orders still open at ``end`` have no
      ``received_date``.
    """
    if n_orders < 1:
        raise ValueError("n_orders must be positive")
    rng = np.random.default_rng(seed)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    span_days = (end - start).days + 1
    suppliers = np.array(list(SUPPLIER_FACTORS))

    order_date = start + pd.to_timedelta(np.sort(rng.integers(0, span_days, n_orders)), unit="D")
    supplier = rng.choice(suppliers, size=n_orders)
    factor = np.array([SUPPLIER_FACTORS[s] for s in supplier])
    noise = rng.normal(0, 4, n_orders)
    quantity = rng.integers(10, 501, n_orders)
    resend = rng.random(n_orders) < resend_share
    messy = rng.random(n_orders) < messy_id_share

    lead_days = np.maximum(1, np.round(7 * scenario_lead_time_weeks(order_date) * factor + noise)).astype(int)
    received_date = order_date + pd.to_timedelta(lead_days, unit="D")
    is_open = received_date > end
    promised_days = np.round(7 * QUOTED_WEEKS * factor).astype(int)
    raw_supplier = [f" {s.lower()} " if m else str(s) for s, m in zip(supplier, messy, strict=True)]

    rows = []
    for k in range(n_orders):
        base = {
            "po_id": f"PO-{k + 1:05d}",
            "supplier_id": raw_supplier[k],
            "order_date": order_date[k].strftime("%Y-%m-%d"),
            "promised_days": int(promised_days[k]),
            "quantity": int(quantity[k]),
        }
        open_snapshot = {
            **base,
            "received_date": None,
            "ingested_at": (order_date[k] + pd.Timedelta(days=1, hours=6)).strftime("%Y-%m-%d %H:%M:%S"),
        }
        if is_open[k]:
            rows.append(open_snapshot)
            continue
        if resend[k]:
            rows.append(open_snapshot)
        rows.append(
            {
                **base,
                "received_date": received_date[k].strftime("%Y-%m-%d"),
                "ingested_at": (received_date[k] + pd.Timedelta(days=1, hours=6)).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    columns = ["po_id", "supplier_id", "order_date", "received_date", "promised_days", "quantity", "ingested_at"]
    frame = pd.DataFrame(rows, columns=columns)
    return frame.sort_values(["ingested_at", "po_id"], ignore_index=True)


def end_consumer_demand(n_periods=60, seed=0, base=100.0, noise_sd=5.0, shocks=((20, 25, 30.0), (40, 45, -20.0))):
    """Monthly end-consumer demand: a flat level, normal noise and step shocks.

    ``shocks`` holds ``(first_period, stop_period, change)`` tuples.
    """
    rng = np.random.default_rng(seed)
    demand = base + rng.normal(0, noise_sd, n_periods)
    for first, stop, change in shocks:
        demand[first:stop] += change
    return demand


def backlog_scenario():
    """Fictional revenue, backlog and unit counts for one equipment supplier.

    Values are in arbitrary billions and units. They were typed in for the
    exercise and do not describe any company.
    """
    return pd.DataFrame(
        {
            "year": [2019, 2020, 2021, 2022, 2023, 2024],
            "revenue_bn": [11.8, 14.0, 18.6, 21.2, 27.6, 28.3],
            "backlog_bn": [15.6, 26.0, 33.0, 40.4, 38.9, 36.0],
            "advanced_units": [26, 31, 42, 55, 53, 44],
            "standard_units": [218, 226, 239, 234, 306, 290],
        }
    )
