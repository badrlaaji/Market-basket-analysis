"""Tests for scripts.seed_source: the demo sales in the shop's database."""

import pandas as pd
import psycopg

from scripts.seed_source import sales_rows, write_sales
from tests.database import database_url


def standard_sales() -> pd.DataFrame:
    """Two sales on two dates, as pipeline.ingest standardises them."""
    return pd.DataFrame(
        {
            "invoice": ["1", "2"],
            "stock_code": ["A", "B"],
            "description": ["MUG", None],
            "quantity": pd.array([6, 1], dtype="Int64"),
            "invoice_date": pd.to_datetime(["2011-11-08 10:00", "2011-12-09 12:50"]),
            "price": [2.5, 1.0],
            "customer_id": [17850.0, None],
            "country": ["France", "Spain"],
        }
    )


def test_until_keeps_the_sales_before_a_date() -> None:
    """--until replays the past: the day itself is left out."""
    assert len(sales_rows(standard_sales(), None)) == 2
    assert sales_rows(standard_sales(), "2011-12-09")["invoice_no"].tolist() == ["1"]


def test_write_sales_replaces_the_table() -> None:
    url = database_url()
    with psycopg.connect(url) as connection:
        connection.execute("DROP TABLE IF EXISTS sales")
        with open("infra/db/source.sql") as file:
            connection.execute(file.read())
    write_sales(sales_rows(standard_sales(), None), url)
    write_sales(sales_rows(standard_sales(), None), url)
    with psycopg.connect(url) as connection:
        rows = connection.execute(
            "SELECT invoice_no, product_name, qty, client_id FROM sales ORDER BY 1"
        ).fetchall()
    assert rows == [("1", "MUG", 6, 17850), ("2", None, 1, None)]
