"""Tests for pipeline.customers (customer card), on tiny hand-made DataFrames."""

from datetime import date, datetime

import pandas as pd
import pytest

from pipeline.customers import (
    build_customer_orders,
    build_customer_products,
    build_customer_profiles,
    build_lost_products,
    reference_date,
)

ROWS = [
    # invoice, stock_code, invoice_date, customer_id, country
    ("1", "A", datetime(2011, 1, 1, 9), 1.0, "United Kingdom"),
    ("1", "B", datetime(2011, 1, 1, 9), 1.0, "United Kingdom"),
    ("2", "A", datetime(2011, 1, 11, 9), 1.0, "United Kingdom"),
    ("2", "C", datetime(2011, 1, 11, 9), 1.0, "United Kingdom"),
    ("3", "A", datetime(2011, 1, 21, 9), 1.0, "France"),
    ("3", "C", datetime(2011, 1, 21, 9), 1.0, "France"),
    ("4", "B", datetime(2011, 2, 20, 9), 1.0, "United Kingdom"),
    ("4", "C", datetime(2011, 2, 20, 9), 1.0, "United Kingdom"),
    ("5", "A", datetime(2011, 2, 28, 9), 2.0, "Spain"),
    ("6", "B", datetime(2011, 2, 28, 15), 2.0, "Spain"),  # same day: one order day
    ("7", "A", datetime(2011, 2, 28, 16), None, "Spain"),  # guest order: ignored
]
REF = date(2011, 3, 1)  # day after the last invoice


@pytest.fixture
def clean() -> pd.DataFrame:
    """Customer 1: 4 orders, gaps 10, 10, 30 days. Customer 2: 2 invoices, 1 day."""
    columns = ["invoice", "stock_code", "invoice_date", "customer_id", "country"]
    return pd.DataFrame(ROWS, columns=columns).assign(quantity=1, price=10.0)


def test_reference_date(clean: pd.DataFrame) -> None:
    """The day after the last invoice, as for the segments."""
    assert reference_date(clean) == REF


def test_customer_profiles(clean: pd.DataFrame) -> None:
    """Median gap 10 (not the mean 16.7); one order day: no rhythm."""
    profiles = build_customer_profiles(clean).set_index("customer_id")
    assert profiles.index.tolist() == [1, 2]
    one, two = profiles.loc[1], profiles.loc[2]
    assert (one["country"], one["first_order"], one["n_order_days"]) == (
        "United Kingdom",
        "2011-01-01",
        4,
    )
    assert one["usual_gap_days"] == 10.0
    assert (two["n_order_days"], two["first_order"]) == (1, "2011-02-28")
    assert pd.isna(two["usual_gap_days"])


def test_customer_products_ranked(clean: pd.DataFrame) -> None:
    """Most orders first; tie between A and C: the most recent (C) first."""
    products = build_customer_products(clean, top=10)
    one = products[products["customer_id"] == 1]
    assert one["stock_code"].tolist() == ["C", "A", "B"]
    assert one["rank"].tolist() == [1, 2, 3]
    assert one["n_orders"].tolist() == [3, 3, 2]
    # C: days 11 Jan, 21 Jan, 20 Feb (gaps 10, 30); A: every 10 days, B: 50 days
    assert one["usual_gap_days"].tolist() == [20.0, 10.0, 50.0]
    assert one["days_since"].tolist() == [9, 39, 9]
    assert build_customer_products(clean, top=1)["stock_code"].tolist() == ["C", "A"]


def test_lost_products(clean: pd.DataFrame) -> None:
    """A: 3 orders every 10 days, none for 39 days while the customer ordered again.

    B has only 2 orders; C was in the last order: neither is lost.
    """
    lost = build_lost_products(clean, REF)
    assert lost[["customer_id", "stock_code"]].values.tolist() == [[1, "A"]]
    row = lost.iloc[0]
    assert (row["n_orders"], row["usual_gap_days"], row["days_since"]) == (3, 10.0, 39)


def test_lost_products_needs_a_gap_twice_the_habit(clean: pd.DataFrame) -> None:
    """On 2011-02-10, A was last bought 20 days ago: exactly 2 x 10, not lost yet."""
    before = clean[clean["invoice_date"] < datetime(2011, 2, 10)]
    extra = pd.DataFrame(
        [("8", "B", datetime(2011, 2, 9, 9), 1.0, "United Kingdom", 1, 10.0)],
        columns=clean.columns,
    )
    lost = build_lost_products(pd.concat([before, extra]), date(2011, 2, 10))
    assert lost.empty


def test_customer_spend_by_year_and_season() -> None:
    """Spend in the last 12 months and the 12 before; share of order days in Q4."""
    rows = [
        # invoice, stock_code, invoice_date, customer_id, country, quantity, price
        ("1", "A", datetime(2009, 11, 10, 9), 1.0, "UK", 2, 5.0),  # 12 months before
        ("2", "A", datetime(2010, 10, 20, 9), 1.0, "UK", 1, 30.0),
        ("3", "B", datetime(2010, 12, 1, 9), 1.0, "UK", 1, 20.0),
        ("4", "B", datetime(2011, 2, 28, 9), 2.0, "UK", 1, 5.0),  # sets REF
    ]
    columns = ["invoice", "stock_code", "invoice_date", "customer_id", "country"]
    clean = pd.DataFrame(rows, columns=[*columns, "quantity", "price"])
    profiles = build_customer_profiles(clean).set_index("customer_id")
    assert profiles.loc[1, ["spend_12m", "spend_prev_12m", "q4_share"]].tolist() == [
        50.0,
        10.0,
        1.0,  # Nov, Oct, Dec
    ]
    assert profiles.loc[2, ["spend_12m", "spend_prev_12m", "q4_share"]].tolist() == [
        5.0,
        0.0,
        0.0,
    ]


def test_customer_products_count_order_days() -> None:
    """Two invoices of the same product on the same day are one order."""
    rows = [
        ("1", "A", datetime(2011, 1, 1, 9), 1.0, "Spain"),
        ("2", "A", datetime(2011, 1, 1, 15), 1.0, "Spain"),
        ("3", "A", datetime(2011, 1, 11, 9), 1.0, "Spain"),
    ]
    columns = ["invoice", "stock_code", "invoice_date", "customer_id", "country"]
    lines = pd.DataFrame(rows, columns=columns).assign(quantity=1, price=10.0)
    products = build_customer_products(lines)
    assert products["n_orders"].tolist() == [2]


def test_customer_orders_one_row_per_day() -> None:
    """Two invoices on one day are one order; unknown customers are left out."""
    clean = pd.DataFrame(
        {
            "customer_id": [1.0, 1.0, 1.0, None],
            "invoice_date": pd.to_datetime(
                ["2011-01-03 09:00", "2011-01-03 17:00"]
                + ["2011-02-01 00:00", "2011-02-01 00:00"]
            ),
            "quantity": [2, 1, 3, 9],
            "price": [5.0, 1.0, 2.0, 9.0],
            "country": ["France"] * 4,
        }
    )
    orders = build_customer_orders(clean)
    assert orders.to_dict("list") == {
        "customer_id": [1, 1],
        "day": ["2011-01-03", "2011-02-01"],
        "amount": [11.0, 6.0],
    }
