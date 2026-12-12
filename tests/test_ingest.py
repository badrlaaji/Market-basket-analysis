"""Tests for pipeline.dataset and pipeline.ingest on tiny fabricated data."""

from pathlib import Path
from typing import ClassVar, Self

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pipeline import ingest
from pipeline.dataset import STANDARD_COLUMNS, check_dataset, load_dataset
from pipeline.ingest import read_csv, read_excel, read_postgres, summarize, to_standard

UCI_COLUMNS = load_dataset()["columns"]  # the repository's dataset.toml
SHOP_COLUMNS = {  # another shop, other column names, no country
    "invoice": "invoice_no",
    "stock_code": "product_code",
    "description": "product_name",
    "quantity": "qty",
    "invoice_date": "sold_at",
    "price": "unit_price",
    "customer_id": "client_id",
}


def dataset(**changes: object) -> dict:
    """A valid dataset description; changes replace its sections."""
    base = {"source": {"type": "csv", "path": "sales.csv"}, "columns": SHOP_COLUMNS}
    return base | changes


def test_repository_dataset_is_valid() -> None:
    """dataset.toml describes the UCI Excel file with every standard column."""
    uci = load_dataset()
    assert uci["source"]["type"] == "excel"
    assert sorted(uci["columns"]) == sorted(STANDARD_COLUMNS)


def test_check_dataset_rejects_missing_required_column() -> None:
    """Without a price column the pipeline cannot work: clear error."""
    columns = {k: v for k, v in SHOP_COLUMNS.items() if k != "price"}
    with pytest.raises(ValueError, match="price"):
        check_dataset(dataset(columns=columns))


def test_check_dataset_rejects_unknown_source_and_missing_query() -> None:
    """Only excel, csv and postgres; postgres needs a query."""
    with pytest.raises(ValueError, match="type"):
        check_dataset(dataset(source={"type": "mysql", "path": "x"}))
    with pytest.raises(ValueError, match="query"):
        check_dataset(dataset(source={"type": "postgres"}))


def test_read_excel_keeps_codes_as_text(tmp_path: Path) -> None:
    """Mixed codes of every sheet become text, readable by Parquet."""
    xlsx = tmp_path / "tiny.xlsx"
    sheet_1 = pd.DataFrame(
        {
            "Invoice": [489434, "C489449"],
            "StockCode": [85048, "79323P"],
            "Description": ["PINK CHERRY LIGHTS", 21494],
        }
    )
    sheet_2 = pd.DataFrame(
        {"Invoice": [489435], "StockCode": [22041], "Description": [None]}
    )
    with pd.ExcelWriter(xlsx) as writer:
        sheet_1.to_excel(writer, sheet_name="Year 2009-2010", index=False)
        sheet_2.to_excel(writer, sheet_name="Year 2010-2011", index=False)

    df = read_excel(xlsx, UCI_COLUMNS)

    assert df["Invoice"].tolist() == ["489434", "C489449", "489435"]
    assert df["StockCode"].tolist() == ["85048", "79323P", "22041"]
    assert df["Description"].tolist()[:2] == ["PINK CHERRY LIGHTS", "21494"]
    assert df["Description"].isna().tolist() == [False, False, True]


def test_to_standard_renames_and_marks_bad_values_missing(tmp_path: Path) -> None:
    """Shop names become standard; unreadable values become missing, not errors."""
    csv = tmp_path / "sales.csv"
    csv.write_text(
        "invoice_no,product_code,product_name,qty,sold_at,unit_price,client_id\n"
        "00012,85123A,HEART,6,2011-03-01 10:00,2.55,17850\n"
        "00013,85123A,HEART,six,2011-03-02 11:00,2.55,\n"  # quantity is text
        "00014,22423,CAKESTAND,1.5,not a date,abc,12346\n"  # 3 bad values
    )

    df = to_standard(read_csv(csv, SHOP_COLUMNS), SHOP_COLUMNS)

    assert df.columns.tolist() == STANDARD_COLUMNS
    assert df["invoice"].tolist() == ["00012", "00013", "00014"]  # zeros kept
    assert df["quantity"].tolist()[0] == 6
    assert df["quantity"].isna().tolist() == [False, True, True]  # 1.5 is not whole
    assert df["invoice_date"].isna().tolist() == [False, False, True]
    assert df["price"].isna().tolist() == [False, False, True]
    assert df["customer_id"].isna().tolist() == [False, True, False]
    assert df["country"].isna().all()  # column absent in this shop


def test_to_standard_uses_the_date_format() -> None:
    """Day-first text dates are read with the format of dataset.toml."""
    raw = pd.DataFrame({name: ["1"] for name in SHOP_COLUMNS.values()})
    raw["sold_at"] = ["03/02/2011 10:00"]
    df = to_standard(raw, SHOP_COLUMNS, date_format="%d/%m/%Y %H:%M")
    assert df["invoice_date"].tolist() == [pd.Timestamp("2011-02-03 10:00")]


def test_to_standard_names_the_missing_shop_column() -> None:
    """A column named in dataset.toml but absent from the data: clear error."""
    raw = pd.DataFrame({"invoice_no": ["1"]})
    with pytest.raises(ValueError, match="product_code"):
        to_standard(raw, SHOP_COLUMNS)


def test_read_postgres_builds_a_dataframe(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rows and column names come from the cursor; the connection is closed."""
    calls = {}

    class Column:
        def __init__(self, name: str) -> None:
            self.name = name

    class FakeCursor:
        description: ClassVar = [Column("invoice_no"), Column("qty")]

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            calls["cursor_closed"] = True

        def execute(self, query: str) -> None:
            calls["query"] = query

        def fetchall(self) -> list[tuple]:
            return [("00012", 6), ("00013", 2)]

    class FakeConnection:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            calls["connection_closed"] = True

        def cursor(self) -> FakeCursor:
            return FakeCursor()

    def fake_connect(dsn: str) -> FakeConnection:
        calls["dsn"] = dsn
        return FakeConnection()

    monkeypatch.setattr(ingest.psycopg, "connect", fake_connect)

    df = read_postgres("SELECT invoice_no, qty FROM sales", "postgresql://shop")

    assert df.to_dict("list") == {"invoice_no": ["00012", "00013"], "qty": [6, 2]}
    assert calls["query"] == "SELECT invoice_no, qty FROM sales"
    assert calls["dsn"] == "postgresql://shop"
    assert calls["cursor_closed"] and calls["connection_closed"]


def test_postgres_source_needs_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """The connection string is never in the repository: it must be set."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    source = {"type": "postgres", "query": "SELECT 1"}
    with pytest.raises(SystemExit, match="DATABASE_URL"):
        ingest.read_source(dataset(source=source))


def test_standard_parquet_types(tmp_path: Path) -> None:
    """Dates are microseconds (Spark cannot read nanoseconds); codes are text."""
    raw = pd.DataFrame(
        {
            "invoice_no": ["1"],
            "product_code": ["85123A"],
            "product_name": ["HEART"],
            "qty": ["6"],
            "sold_at": ["2011-03-01 10:00"],
            "unit_price": ["2.55"],
            "client_id": ["17850"],
        }
    )
    parquet = tmp_path / "raw.parquet"
    ingest.write_parquet(to_standard(raw, SHOP_COLUMNS), parquet)
    schema = pq.read_schema(parquet)
    assert schema.field("invoice_date").type == pa.timestamp("us")
    assert schema.field("stock_code").type == pa.string()
    assert schema.field("quantity").type == pa.int64()


def test_summarize_counts() -> None:
    """Cancellations, missing customers and exact duplicates are counted."""
    df = pd.DataFrame(
        {
            "invoice": ["489434", "489434", "C489449", "489450"],
            "customer_id": [13085.0, 13085.0, None, 12345.0],
            "invoice_date": pd.to_datetime(
                ["2009-12-01", "2009-12-01", "2009-12-02", "2009-12-03"]
            ),
        }
    )

    summary = summarize(df, cancellation_prefix="C")

    assert summary["rows"] == 4
    assert summary["cancellations"] == 1
    assert summary["missing_customers"] == 1
    assert summary["duplicate_rows"] == 1
