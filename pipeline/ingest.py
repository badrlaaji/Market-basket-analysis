"""Read the shop's sales (Excel, CSV or PostgreSQL) into one standard Parquet file.

dataset.toml says where the data is and what its columns are called.
"""

import os
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg

from pipeline.dataset import ROOT, STANDARD_COLUMNS, load_dataset

INTERIM = ROOT / "data" / "interim"
RAW_PARQUET = INTERIM / "raw.parquet"
# Codes mix numbers and text (489434, C489449; 4 descriptions are numbers):
# read them as text, else Parquet fails and "00012" would lose its zeros
TEXT_COLUMNS = ["invoice", "stock_code", "description", "country"]


def text_dtypes(columns: dict[str, str]) -> dict[str, type]:
    """dtype argument of pandas: the shop's text columns read as str."""
    return {columns[name]: str for name in TEXT_COLUMNS if name in columns}


def concat_sheets(sheets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Stack all sheets into one DataFrame."""
    return pd.concat(sheets.values(), ignore_index=True)


def read_excel(path: Path, columns: dict[str, str]) -> pd.DataFrame:
    """Read every sheet of an Excel file, codes as text."""
    return concat_sheets(
        pd.read_excel(path, sheet_name=None, dtype=text_dtypes(columns))
    )


def read_csv(path: Path, columns: dict[str, str]) -> pd.DataFrame:
    """Read a CSV file, codes as text."""
    return pd.read_csv(path, dtype=text_dtypes(columns))


def read_postgres(query: str, dsn: str, columns: dict[str, str]) -> pd.DataFrame:
    """Run one SELECT on PostgreSQL and return its rows, codes as text.

    The rows go through a temporary CSV file: 1 million rows as Python objects
    would need several times more memory.
    """
    copy_query = (
        f"COPY ({query.strip().rstrip(';')}) TO STDOUT WITH (FORMAT csv, HEADER)"
    )
    INTERIM.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=INTERIM) as file:
        # In UTC: summer and winter time in one column would not be readable
        with (
            psycopg.connect(dsn, options="-c timezone=UTC") as connection,
            connection.cursor().copy(copy_query) as copy,
        ):
            for block in copy:
                file.write(block)
        file.seek(0)
        # Only an empty cell is missing: a product may be called "NA"
        return pd.read_csv(
            file, dtype=text_dtypes(columns), keep_default_na=False, na_values=[""]
        )


def read_source(dataset: dict[str, Any]) -> pd.DataFrame:
    """Read the shop's data from the source named in dataset.toml."""
    source, columns = dataset["source"], dataset["columns"]
    if source["type"] == "postgres":
        dsn = os.environ.get("DATABASE_URL")  # never written in the repository
        if not dsn:
            raise SystemExit("Set DATABASE_URL: see infra/make_env.sh")
        return read_postgres(source["query"], dsn, columns)
    path = ROOT / source["path"]
    if source["type"] == "excel":
        return read_excel(path, columns)
    return read_csv(path, columns)


def whole_numbers(values: pd.Series) -> pd.Series:
    """Numbers without decimals; text or 1.5 becomes missing."""
    numbers = pd.to_numeric(values, errors="coerce")
    return numbers.where(numbers == numbers.round()).astype("Int64")


def to_dates(values: pd.Series, date_format: str | None) -> pd.Series:
    """Dates without time zone (ISO unless a format is given); unreadable: missing."""
    dates = pd.to_datetime(values, format=date_format or "ISO8601", errors="coerce")
    if dates.dt.tz is not None:
        dates = dates.dt.tz_convert(None)  # UTC, as Spark expects plain timestamps
    return dates


def to_standard(
    df: pd.DataFrame, columns: dict[str, str], date_format: str | None = None
) -> pd.DataFrame:
    """Shop columns -> standard columns; bad values become missing, not errors.

    The ETL then removes rows with a missing required value and counts them.
    """
    absent = [name for name in columns.values() if name not in df.columns]
    if absent:
        raise ValueError(f"Columns not found in the data: {absent}")
    shop = {
        name: df[columns[name]] if name in columns else None
        for name in STANDARD_COLUMNS
    }
    out = pd.DataFrame(index=df.index)
    for name in TEXT_COLUMNS:
        out[name] = pd.Series(shop[name], index=df.index, dtype="string").str.strip()
    out["quantity"] = whole_numbers(pd.Series(shop["quantity"], index=df.index))
    out["invoice_date"] = to_dates(
        pd.Series(shop["invoice_date"], index=df.index), date_format
    )
    out["price"] = pd.to_numeric(
        pd.Series(shop["price"], index=df.index), errors="coerce"
    )
    out["customer_id"] = pd.to_numeric(
        pd.Series(shop["customer_id"], index=df.index), errors="coerce"
    )
    out = out.replace({"": pd.NA})  # empty text is missing too
    return out[STANDARD_COLUMNS]


def write_parquet(df: pd.DataFrame, dest: Path) -> None:
    """Write the standard table; Spark cannot read nanosecond timestamps."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(dest, index=False, coerce_timestamps="us")


def summarize(df: pd.DataFrame, cancellation_prefix: str) -> dict[str, object]:
    """Count rows, cancellations, missing customers and exact duplicates."""
    return {
        "rows": len(df),
        "cancellations": int(
            df["invoice"].str.startswith(cancellation_prefix).fillna(False).sum()
        ),
        "missing_customers": int(df["customer_id"].isna().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "first_date": df["invoice_date"].min(),
        "last_date": df["invoice_date"].max(),
    }


def main() -> None:
    """Source -> standard Parquet, then read it back and print a summary."""
    dataset = load_dataset()
    print(f"Source: {dataset['source']['type']}")
    df = to_standard(
        read_source(dataset), dataset["columns"], dataset["source"].get("date_format")
    )
    write_parquet(df, RAW_PARQUET)
    back = pd.read_parquet(RAW_PARQUET)  # read back: proves the file is usable
    print(
        f"Wrote {RAW_PARQUET.relative_to(ROOT)} ({RAW_PARQUET.stat().st_size:,} bytes)"
    )
    prefix = dataset["cleaning"]["cancellation_prefix"]
    for key, value in summarize(back, prefix).items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
