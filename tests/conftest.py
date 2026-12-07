import pandas as pd
import pytest


def tiny_raw_tables():
    """Hand-sized raw inputs whose model outputs are worked out in the tests."""
    purchase_orders = pd.DataFrame(
        [
            # PO-1 was extracted while open, then again once received: staging keeps the later one.
            ("PO-1", "SUP-A", "2024-01-01", None, 12, 100, "2024-01-02 06:00:00"),
            ("PO-1", "SUP-A", "2024-01-01", "2024-01-11", 12, 100, "2024-01-12 06:00:00"),
            ("PO-2", " sup-a ", "2024-01-15", "2024-02-04", 12, 50, "2024-02-05 06:00:00"),
            ("PO-3", "SUP-B", "2024-02-01", None, 7, 10, "2024-02-02 06:00:00"),
            ("PO-4", "SUP-B", "2024-02-10", "2024-02-15", 7, 20, "2024-02-16 06:00:00"),
        ],
        columns=["po_id", "supplier_id", "order_date", "received_date", "promised_days", "quantity", "ingested_at"],
    )
    tier_orders = pd.DataFrame(
        {
            "period": list(range(5)) * 3,
            "tier_level": [0] * 5 + [1] * 5 + [2] * 5,
            "order_qty": [4.0, 8.0, 4.0, 8.0, 4.0] + [0.0, 2.0, 10.0, 2.0, 10.0] + [0.0, 0.0, 0.0, 0.0, 12.0],
        }
    )
    tier_config = pd.DataFrame(
        {
            "tier_level": [0, 1, 2],
            "tier_name": ["Consumer", "Retailer", "Wholesaler"],
            "lead_time": [0, 1, 2],
            "amplification": pd.array([None, 1.0, 1.0], dtype="Float64"),
            "initial_inventory": pd.array([None, 12.0, 5.0], dtype="Float64"),
        }
    )
    financials = pd.DataFrame(
        {
            "year": [2021, 2020],
            "revenue_bn": [12.0, 10.0],
            "backlog_bn": [18.0, 15.0],
            "advanced_units": [3, 1],
            "standard_units": [9, 3],
        }
    )
    return {
        "raw_purchase_orders": purchase_orders,
        "raw_tier_orders": tier_orders,
        "raw_tier_config": tier_config,
        "raw_supplier_financials": financials,
    }


@pytest.fixture
def tiny_raw():
    return tiny_raw_tables()
