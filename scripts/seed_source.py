"""Fill the demo shop's database (shop_source) with the UCI sales.

A real shop already has its database: this script is for the demo only.
Run: SEED_URL=postgresql://... python -m scripts.seed_source [--until 2011-11-09]
"""

import argparse
import os

import pandas as pd
import psycopg

from pipeline.ingest import read_excel, to_standard
from pipeline.load import copy_rows
from scripts import download_data

UCI_COLUMNS = {  # standard name -> column of the Excel file
    "invoice": "Invoice",
    "stock_code": "StockCode",
    "description": "Description",
    "quantity": "Quantity",
    "invoice_date": "InvoiceDate",
    "price": "Price",
    "customer_id": "Customer ID",
    "country": "Country",
}
SALES_COLUMNS = {  # standard name -> column of the sales table
    "invoice": "invoice_no",
    "stock_code": "product_code",
    "description": "product_name",
    "quantity": "qty",
    "invoice_date": "sold_at",
    "price": "unit_price",
    "customer_id": "client_id",
    "country": "country",
}


def sales_rows(standard: pd.DataFrame, until: str | None) -> pd.DataFrame:
    """Rows of the sales table; until: only the sales before this day."""
    if until:
        standard = standard[standard["invoice_date"] < pd.Timestamp(until)]
    sales = standard.rename(columns=SALES_COLUMNS)[list(SALES_COLUMNS.values())]
    return sales.astype({"client_id": "Int64"})


def write_sales(sales: pd.DataFrame, url: str) -> None:
    """Replace the content of the sales table, all or nothing."""
    with psycopg.connect(url) as connection, connection.cursor() as cursor:
        cursor.execute("DELETE FROM sales")
        step = 100_000  # rows as Python objects: a part at a time saves memory
        for start in range(0, len(sales), step):
            copy_rows(cursor, "sales", sales.iloc[start : start + step])


def main() -> None:
    """Excel file -> sales table."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--until", help="keep the sales before this day (YYYY-MM-DD)")
    until = parser.parse_args().until
    url = os.environ.get("SEED_URL")
    if not url:
        raise SystemExit("Set SEED_URL: see infra/make_env.sh")
    download_data.main()
    standard = to_standard(read_excel(download_data.RAW_XLSX, UCI_COLUMNS), UCI_COLUMNS)
    sales = sales_rows(standard, until)
    write_sales(sales, url)
    print(f"sales: {len(sales):,} rows, last {sales['sold_at'].max()}")


if __name__ == "__main__":
    main()
