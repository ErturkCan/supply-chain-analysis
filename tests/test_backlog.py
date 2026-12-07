import pandas as pd
import pytest

from supply_chain.backlog import backlog_ratios


def test_ratios_by_hand():
    frame = pd.DataFrame(
        {
            "year": [2021, 2020],
            "revenue_bn": [12.0, 10.0],
            "backlog_bn": [18.0, 15.0],
            "advanced_units": [3, 1],
            "standard_units": [9, 3],
        }
    )
    out = backlog_ratios(frame)
    assert out["year"].tolist() == [2020, 2021]
    assert out["backlog_to_revenue"].tolist() == [1.5, 1.5]
    assert out["backlog_months"].tolist() == [18.0, 18.0]
    assert pd.isna(out.loc[0, "implied_bookings_bn"])
    assert out.loc[1, "implied_bookings_bn"] == 15.0  # 12 + (18 - 15)
    assert out.loc[1, "book_to_bill"] == 1.25
    assert out.loc[1, "revenue_growth"] == pytest.approx(0.2)
    assert out["advanced_unit_share"].tolist() == [0.25, 0.25]


@pytest.mark.parametrize(
    "change",
    [
        {"revenue_bn": [0.0, 1.0]},
        {"backlog_bn": [-1.0, 1.0]},
        {"year": [2020, 2020]},
    ],
)
def test_rejects_bad_inputs(change):
    frame = pd.DataFrame(
        {
            "year": [2020, 2021],
            "revenue_bn": [1.0, 1.0],
            "backlog_bn": [1.0, 1.0],
            "advanced_units": [1, 1],
            "standard_units": [1, 1],
        }
    )
    with pytest.raises(ValueError):
        backlog_ratios(frame.assign(**change))


def test_rejects_missing_columns():
    with pytest.raises(ValueError):
        backlog_ratios(pd.DataFrame({"year": [2020]}))
