"""Clean the standard transactions with PySpark: raw.parquet -> clean.parquet.

Also writes the cancellations still to subtract from spending
(cancellations.parquet) and how many rows each rule removed (quality.json).
"""

import json

from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

from pipeline.dataset import REQUIRED_COLUMNS, ROOT, STANDARD_COLUMNS, load_dataset
from pipeline.spark_session import build_spark

INTERIM = ROOT / "data" / "interim"
RAW_PARQUET = INTERIM / "raw.parquet"
CLEAN_PARQUET = INTERIM / "clean.parquet"
CANCELLATIONS_PARQUET = INTERIM / "cancellations.parquet"
QUALITY_JSON = INTERIM / "quality.json"

CLEANING = load_dataset()["cleaning"]
CANCELLATION_PREFIX = CLEANING["cancellation_prefix"]
NON_PRODUCT_CODES = CLEANING["non_product_codes"]
MAX_REMOVED_SHARE = CLEANING["max_removed_share"]
MAX_PRICE_RATIO = CLEANING["max_price_ratio"]
# A cancellation undoes the purchase with the same customer, product and units
MATCH_KEYS = ["customer_id", "stock_code", "units", "match_rank"]


def select_columns(df: DataFrame) -> DataFrame:
    """Keep the standard columns, in the standard order."""
    return df.select(STANDARD_COLUMNS)


def normalize_stock_code(df: DataFrame) -> DataFrame:
    """Trim spaces and upper-case stock codes ("85123a " -> "85123A")."""
    return df.withColumn("stock_code", F.upper(F.trim("stock_code")))


def drop_missing_required(df: DataFrame) -> DataFrame:
    """Remove rows without invoice, product, quantity, date or price."""
    return df.dropna(subset=REQUIRED_COLUMNS)


def drop_exact_duplicates(df: DataFrame) -> DataFrame:
    """Remove rows identical on every column."""
    return df.dropDuplicates()


def is_cancellation() -> Column:
    """True for cancelled invoices (number starting with the prefix, "C")."""
    return F.col("invoice").startswith(CANCELLATION_PREFIX)


def numbered(df: DataFrame, units: Column) -> DataFrame:
    """Add units and a rank among the lines with the same customer, product, units.

    The rank pairs the 1st cancellation with the 1st purchase, the 2nd with
    the 2nd, etc.: one cancellation never removes two purchases.
    """
    same = Window.partitionBy("customer_id", "stock_code", "units").orderBy(
        "invoice_date", "invoice"
    )
    return df.withColumn("units", units).withColumn(
        "match_rank", F.row_number().over(same)
    )


def purchases_and_cancellations(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Split the lines, both numbered for the pairing."""
    purchases = numbered(df.filter(~is_cancellation()), F.col("quantity"))
    cancellations = numbered(df.filter(is_cancellation()), -F.col("quantity"))
    return purchases, cancellations


def drop_cancelled_orders(df: DataFrame) -> DataFrame:
    """Remove cancellations and the purchase each one undoes.

    An 80,995-unit order cancelled the same day is not a sale. Purchases
    without a customer are kept (null keys never match).
    """
    purchases, cancellations = purchases_and_cancellations(df)
    kept = purchases.join(cancellations.select(MATCH_KEYS), MATCH_KEYS, "left_anti")
    return kept.drop("units", "match_rank")


def unpaired_cancellations(df: DataFrame) -> DataFrame:
    """Cancellations that undo no purchase line (partial returns, older orders)."""
    purchases, cancellations = purchases_and_cancellations(df)
    alone = cancellations.join(purchases.select(MATCH_KEYS), MATCH_KEYS, "left_anti")
    return alone.drop("units", "match_rank")


def drop_invalid_quantity_price(df: DataFrame) -> DataFrame:
    """Keep rows with a positive quantity and a positive price."""
    return df.filter((F.col("quantity") > 0) & (F.col("price") > 0))


def drop_non_products(df: DataFrame) -> DataFrame:
    """Remove postage, fees, adjustments, tests and gift vouchers."""
    return df.filter(~F.col("stock_code").isin(NON_PRODUCT_CODES))


def cast_customer_id(df: DataFrame) -> DataFrame:
    """Store customer_id as an integer; missing ids stay null."""
    return df.withColumn("customer_id", F.col("customer_id").cast("int"))


# Order matters: duplicates first, so a doubled line cannot pair twice
def drop_price_errors(df: DataFrame, max_ratio: float = MAX_PRICE_RATIO) -> DataFrame:
    """Remove prices over max_ratio x the usual (median) price of the product."""
    usual = df.groupBy("stock_code").agg(F.median("price").alias("usual_price"))
    with_usual = df.join(usual, "stock_code")
    kept = with_usual.filter(F.col("price") <= max_ratio * F.col("usual_price"))
    return kept.select(df.columns)  # same columns and order as before


CLEANING_STEPS = [
    drop_missing_required,
    drop_exact_duplicates,
    drop_cancelled_orders,
    drop_invalid_quantity_price,
    drop_non_products,
    drop_price_errors,  # last: usual prices from real product lines only
]


def prepare(df: DataFrame) -> DataFrame:
    """Standard columns and normalized codes, before any rule."""
    return normalize_stock_code(select_columns(df))


def clean(df: DataFrame) -> DataFrame:
    """Apply every cleaning rule, in order, to the raw DataFrame."""
    df = prepare(df)
    for step in CLEANING_STEPS:
        df = step(df)
    return cast_customer_id(df)


def cancellations_to_subtract(df: DataFrame) -> DataFrame:
    """Unpaired cancellations of known customers and real products: amount < 0."""
    df = drop_exact_duplicates(drop_missing_required(prepare(df)))
    alone = drop_non_products(unpaired_cancellations(df))
    alone = cast_customer_id(alone.filter(F.col("customer_id").isNotNull()))
    return alone.select(
        "customer_id",
        "invoice_date",
        (F.col("quantity") * F.col("price")).alias("amount"),
    )


def removed_counts(df: DataFrame) -> dict[str, int]:
    """Rows before and after cleaning, and how many each rule removed."""
    df = prepare(df)
    before = df.count()
    counts = {"raw_rows": before, "removed": {}}
    for step in CLEANING_STEPS:
        df = step(df)
        after = df.count()
        counts["removed"][step.__name__] = before - after
        before = after
    counts["clean_rows"] = before
    counts["clean_rows_without_customer"] = df.filter(
        F.col("customer_id").isNull()
    ).count()
    return counts


def check_removed_share(counts: dict, max_share: float = MAX_REMOVED_SHARE) -> None:
    """Stop the pipeline when too many rows are removed: the data is not usable."""
    share = 1 - counts["clean_rows"] / counts["raw_rows"] if counts["raw_rows"] else 1.0
    if share > max_share:
        raise SystemExit(
            f"{share:.0%} of the rows were removed (limit {max_share:.0%}): "
            f"check dataset.toml and the source. Removed: {counts['removed']}"
        )


def quality_checks(df: DataFrame) -> dict[str, int]:
    """Count rows that must never remain after cleaning (all 0 except rows)."""
    row = df.agg(
        F.count("*").alias("rows"),
        F.count_if(F.col("description").isNull()).alias("null_description"),
        F.count_if(F.col("invoice").startswith(CANCELLATION_PREFIX)).alias(
            "cancellations"
        ),
        F.count_if(F.col("description").rlike(r"^\d+$")).alias("numeric_description"),
    ).first()
    return row.asDict()


def main() -> None:
    """raw.parquet -> clean.parquet + cancellations + quality report."""
    spark = build_spark("etl")
    raw = spark.read.parquet(str(RAW_PARQUET)).cache()
    counts = removed_counts(raw)
    for rule, removed in counts["removed"].items():
        print(f"{rule}: -{removed:,}")
    check_removed_share(counts)
    clean(raw).write.mode("overwrite").parquet(str(CLEAN_PARQUET))
    cancellations_to_subtract(raw).write.mode("overwrite").parquet(
        str(CANCELLATIONS_PARQUET)
    )
    QUALITY_JSON.write_text(json.dumps(counts, indent=2))
    back = spark.read.parquet(str(CLEAN_PARQUET))
    print(f"Wrote {CLEAN_PARQUET.relative_to(ROOT)}: {counts['clean_rows']:,} rows")
    for key, value in quality_checks(back).items():
        print(f"{key}: {value:,}")
    spark.stop()


if __name__ == "__main__":
    main()
