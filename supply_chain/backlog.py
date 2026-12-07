"""Backlog ratios for a yearly revenue and backlog table."""

REQUIRED_COLUMNS = ("year", "revenue_bn", "backlog_bn", "advanced_units", "standard_units")


def backlog_ratios(frame):
    """Return the yearly table with backlog and bookings ratios added.

    Implied bookings are ``revenue + change in backlog``, which ignores
    cancellations and currency effects; the first year has no bookings value.
    The backlog/revenue ratio compares a stock with an annual flow, so
    ``backlog_months`` is a scale indicator, not a delivery-time estimate.
    """
    missing = set(REQUIRED_COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    if frame["year"].duplicated().any():
        raise ValueError("One row per year is expected")
    if (frame["revenue_bn"] <= 0).any() or (frame["backlog_bn"] < 0).any():
        raise ValueError("Revenue must be positive and backlog non-negative")

    out = frame.sort_values("year").reset_index(drop=True).copy()
    previous_backlog = out["backlog_bn"].shift(1)
    previous_revenue = out["revenue_bn"].shift(1)
    out["backlog_to_revenue"] = out["backlog_bn"] / out["revenue_bn"]
    out["backlog_months"] = 12 * out["backlog_to_revenue"]
    out["implied_bookings_bn"] = out["revenue_bn"] + out["backlog_bn"] - previous_backlog
    out["book_to_bill"] = out["implied_bookings_bn"] / out["revenue_bn"]
    out["revenue_growth"] = out["revenue_bn"] / previous_revenue - 1
    out["advanced_unit_share"] = out["advanced_units"] / (out["advanced_units"] + out["standard_units"])
    return out
