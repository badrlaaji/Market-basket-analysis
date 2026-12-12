"""Tests for pipeline.etl: one test per cleaning rule, on tiny DataFrames."""

from datetime import datetime, timedelta

import pytest
from pyspark.sql import DataFrame, SparkSession

from pipeline.etl import (
    cancellations_to_subtract,
    cast_customer_id,
    check_removed_share,
    clean,
    drop_cancelled_orders,
    drop_exact_duplicates,
    drop_invalid_quantity_price,
    drop_missing_required,
    drop_non_products,
    drop_price_errors,
    normalize_stock_code,
    quality_checks,
    removed_counts,
    select_columns,
)

# Standard columns, as written by pipeline.ingest
RAW_SCHEMA = (
    "invoice string, stock_code string, description string, quantity long, "
    "invoice_date timestamp, price double, customer_id double, country string"
)
DATE = datetime(2010, 12, 1, 8, 26)


def raw_row(
    invoice: str | None = "489434",
    code: str | None = "85123A",
    description: str | None = "WHITE HANGING HEART T-LIGHT HOLDER",
    quantity: int | None = 6,
    price: float | None = 2.55,
    customer: float | None = 13085.0,
    date: datetime | None = DATE,
) -> tuple:
    """Build one raw row; every argument has a valid default."""
    return (
        invoice,
        code,
        description,
        quantity,
        date,
        price,
        customer,
        "United Kingdom",
    )


def raw_df(spark: SparkSession, rows: list[tuple]) -> DataFrame:
    """Build a DataFrame with the standard column names."""
    return spark.createDataFrame(rows, RAW_SCHEMA)


def codes(df: DataFrame) -> list[str]:
    """Return the stock codes of a DataFrame, sorted."""
    return sorted(row.stock_code for row in df.collect())


def invoices(df: DataFrame) -> list[str]:
    """Return the invoices of a DataFrame, sorted."""
    return sorted(row.invoice for row in df.collect())


def test_select_columns(spark: SparkSession) -> None:
    """Standard columns, in the standard order."""
    df = select_columns(raw_df(spark, [raw_row()]))
    assert df.columns == [
        "invoice", "stock_code", "description", "quantity",
        "invoice_date", "price", "customer_id", "country",
    ]  # fmt: skip


def test_normalize_stock_code(spark: SparkSession) -> None:
    """Spaces are trimmed and letters upper-cased."""
    df = raw_df(spark, [raw_row(code="85123a "), raw_row(code="85123A")])
    assert codes(normalize_stock_code(df)) == ["85123A", "85123A"]


def test_drop_missing_required(spark: SparkSession) -> None:
    """No invoice, product, quantity, date or price: removed. No customer: kept."""
    rows = [
        raw_row(code="OK"),
        raw_row(code="NOCUSTOMER", customer=None),
        raw_row(code="NODESCRIPTION", description=None),
        raw_row(code="NOINVOICE", invoice=None),
        raw_row(code=None),
        raw_row(code="NOQUANTITY", quantity=None),
        raw_row(code="NODATE", date=None),
        raw_row(code="NOPRICE", price=None),
    ]
    kept = drop_missing_required(raw_df(spark, rows))
    assert codes(kept) == ["NOCUSTOMER", "NODESCRIPTION", "OK"]


def test_drop_cancelled_orders_removes_the_pair(spark: SparkSession) -> None:
    """The 80,995-unit order and its cancellation both go; other lines stay."""
    rows = [
        raw_row(invoice="581483", code="23843", quantity=80995, customer=16446.0),
        raw_row(invoice="C581484", code="23843", quantity=-80995, customer=16446.0),
        raw_row(invoice="581485", code="23843", quantity=12, customer=16446.0),
    ]
    assert invoices(drop_cancelled_orders(raw_df(spark, rows))) == ["581485"]


def test_one_cancellation_undoes_one_purchase(spark: SparkSession) -> None:
    """Two identical purchases, one cancellation: one purchase is left."""
    later = DATE + timedelta(days=3)
    rows = [
        raw_row(invoice="1", quantity=10),
        raw_row(invoice="2", quantity=10, date=later),
        raw_row(invoice="C3", quantity=-10, date=later),
    ]
    assert invoices(drop_cancelled_orders(raw_df(spark, rows))) == ["2"]


def test_partial_cancellation_is_not_paired(spark: SparkSession) -> None:
    """6 bought, 1 returned: the purchase stays; the return is subtracted later."""
    rows = [raw_row(invoice="1", quantity=6), raw_row(invoice="C2", quantity=-1)]
    assert invoices(drop_cancelled_orders(raw_df(spark, rows))) == ["1"]
    alone = cancellations_to_subtract(raw_df(spark, rows)).collect()
    assert [(r.customer_id, round(r.amount, 2)) for r in alone] == [(13085, -2.55)]


def test_purchase_without_customer_is_kept(spark: SparkSession) -> None:
    """Unknown customer: no pairing possible, the basket stays for the rules."""
    rows = [
        raw_row(invoice="1", customer=None),
        raw_row(invoice="C2", quantity=-6, customer=None),
    ]
    assert invoices(drop_cancelled_orders(raw_df(spark, rows))) == ["1"]
    assert cancellations_to_subtract(raw_df(spark, rows)).count() == 0


def test_cancellations_to_subtract_skips_pairs_and_non_products(
    spark: SparkSession,
) -> None:
    """Paired, postage and duplicated cancellations are not subtracted twice."""
    rows = [
        raw_row(invoice="1", quantity=4),
        raw_row(invoice="C2", quantity=-4),  # paired with 1
        raw_row(invoice="C3", code="POST", quantity=-1, price=18.0),
        raw_row(invoice="C4", code="22423", quantity=-1, price=5.0),
        raw_row(invoice="C4", code="22423", quantity=-1, price=5.0),  # duplicate
    ]
    alone = cancellations_to_subtract(raw_df(spark, rows)).collect()
    assert [(r.customer_id, r.amount) for r in alone] == [(13085, -5.0)]


def test_drop_invalid_quantity_price(spark: SparkSession) -> None:
    """Zero or negative quantity or price is removed."""
    rows = [
        raw_row(code="OK"),
        raw_row(code="Q0", quantity=0),
        raw_row(code="QNEG", quantity=-1),
        raw_row(code="P0", price=0.0),
        raw_row(code="PNEG", price=-1.0),
    ]
    assert codes(drop_invalid_quantity_price(raw_df(spark, rows))) == ["OK"]


def test_drop_non_products(spark: SparkSession) -> None:
    """Postage and gift vouchers go; real products (DCGS..., PADS) stay."""
    rows = [
        raw_row(code="POST"),
        raw_row(code="GIFT_0001_20"),
        raw_row(code="DCGS0058"),
        raw_row(code="PADS"),
    ]
    assert codes(drop_non_products(raw_df(spark, rows))) == ["DCGS0058", "PADS"]


def test_drop_price_errors(spark: SparkSession) -> None:
    """A price over 20 x the usual price of the product is a typing error.

    Measured case: a picnic basket usually at 5.95 sold 60 times at 649.50.
    """
    rows = [
        raw_row(invoice="1", code="22502", price=5.95),
        raw_row(invoice="2", code="22502", price=5.95),
        raw_row(invoice="3", code="22502", price=6.50),  # normal variation
        raw_row(invoice="4", code="22502", price=649.50),  # 109 x usual price
        raw_row(invoice="5", code="85123A", price=2.55),
    ]
    assert invoices(drop_price_errors(raw_df(spark, rows))) == ["1", "2", "3", "5"]


def test_drop_exact_duplicates(spark: SparkSession) -> None:
    """Only rows identical on every column are merged."""
    rows = [raw_row(), raw_row(), raw_row(quantity=12)]
    assert drop_exact_duplicates(raw_df(spark, rows)).count() == 2


def test_cast_customer_id_keeps_missing(spark: SparkSession) -> None:
    """customer_id becomes an integer and missing ids stay as null rows."""
    df = cast_customer_id(raw_df(spark, [raw_row(), raw_row(customer=None)]))
    assert df.schema["customer_id"].dataType.simpleString() == "int"
    assert sorted(r.customer_id or 0 for r in df.collect()) == [0, 13085]


def test_lowercase_m_is_excluded(spark: SparkSession) -> None:
    """Manual entry "m" is normalized to "M", then excluded."""
    df = clean(raw_df(spark, [raw_row(code="m"), raw_row(code="85123A")]))
    assert codes(df) == ["85123A"]


def test_bad_debt_invoice_a_is_excluded(spark: SparkSession) -> None:
    """An "A" invoice with code "B" and a positive price is excluded."""
    bad_debt = raw_row(
        invoice="A563185",
        code="B",
        description="Adjust bad debt",
        quantity=1,
        price=11062.06,
        customer=None,
    )
    df = clean(raw_df(spark, [bad_debt, raw_row()]))
    assert invoices(df) == ["489434"]


def test_removed_counts_per_rule(spark: SparkSession) -> None:
    """Each rule says how many rows it removed; the total adds up."""
    rows = [
        raw_row(invoice="1"),
        raw_row(invoice="1"),  # duplicate
        raw_row(invoice="2", price=None),  # missing price
        raw_row(invoice="3", code="POST"),  # not a product
        raw_row(invoice="4", customer=None),
    ]
    counts = removed_counts(raw_df(spark, rows))
    assert counts["raw_rows"] == 5
    assert counts["clean_rows"] == 2
    assert counts["clean_rows_without_customer"] == 1
    assert counts["removed"] == {
        "drop_missing_required": 1,
        "drop_exact_duplicates": 1,
        "drop_cancelled_orders": 0,
        "drop_invalid_quantity_price": 0,
        "drop_non_products": 1,
        "drop_price_errors": 0,
    }


def test_check_removed_share_stops_unusable_data() -> None:
    """Above the limit the pipeline stops with the counts; below, nothing."""
    counts = {"raw_rows": 100, "clean_rows": 60, "removed": {"drop_x": 40}}
    with pytest.raises(SystemExit, match="40%"):
        check_removed_share(counts, max_share=0.3)
    check_removed_share(counts | {"clean_rows": 94}, max_share=0.3)


def test_quality_checks_count_bad_rows(spark: SparkSession) -> None:
    """The checks count null and numeric descriptions and cancellations."""
    rows = [
        raw_row(),
        raw_row(description=None),
        raw_row(description="21494"),
        raw_row(invoice="C506401"),
    ]
    assert quality_checks(raw_df(spark, rows)) == {
        "rows": 4,
        "null_description": 1,
        "cancellations": 1,
        "numeric_description": 1,
    }
