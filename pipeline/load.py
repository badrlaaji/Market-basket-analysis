"""Load the pipeline outputs into the results database, all or nothing.

Run: LOAD_URL=postgresql://... python -m pipeline.load
"""

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
# Table -> output file; each load replaces their rows
TABLES = {
    "customers": "customers",
    "customer_orders": "customer_orders",
    "customer_products": "customer_products",
    "lost_products": "lost_products",
    "products": "products",
    "rules": "rules",
    "segments": "segment_profiles",
    "segment_top_products": "segment_top_products",
    "segment_transitions": "segment_transitions",
    "monthly_sales": "monthly_sales",
}
NEVER_EMPTY = ["customers", "customer_orders", "products"]


def read_results(outputs: Path = OUTPUTS) -> dict[str, Any]:
    """Read the output files of the pipeline."""

    def read_json(name: str) -> dict:
        return json.loads((outputs / f"{name}.json").read_text())

    return {
        "tables": {
            table: pd.read_parquet(outputs / f"{file}.parquet")
            for table, file in TABLES.items()
        },
        "stats": read_json("stats"),
        "model_report": read_json("model_report"),
        "k_report": read_json("segments_k_report"),
    }


def check_results(results: dict[str, Any]) -> None:
    """Stop before touching the database if a key table is empty."""
    empty = [name for name in NEVER_EMPTY if results["tables"][name].empty]
    if empty:
        raise ValueError(f"Nothing to load for {empty}: the last results are kept")


def to_rows(table: pd.DataFrame) -> list[tuple]:
    """Rows as plain Python values; missing values become None, arrays lists."""
    if "antecedent" in table:
        table = table.assign(antecedent=table["antecedent"].map(list))
    values = table.astype(object)
    return list(values.where(table.notna(), None).itertuples(index=False, name=None))


def replace_table(cursor: psycopg.Cursor, name: str, table: pd.DataFrame) -> None:
    """Delete the old rows and copy the new ones, in the open transaction."""
    # DELETE, not TRUNCATE: the API can still read the old rows until the commit
    cursor.execute(sql.SQL("DELETE FROM {}").format(sql.Identifier(name)))
    copy_rows(cursor, name, table)


def copy_rows(cursor: psycopg.Cursor, name: str, table: pd.DataFrame) -> None:
    """COPY rows into a table: much faster than one INSERT per row."""
    query = sql.SQL("COPY {} ({}) FROM STDIN").format(
        sql.Identifier(name), sql.SQL(", ").join(map(sql.Identifier, table.columns))
    )
    with cursor.copy(query) as copy:
        for row in to_rows(table):
            copy.write_row(row)


def save_call_list(cursor: psycopg.Cursor, customers: pd.DataFrame, as_of: str) -> None:
    """Keep who was to call at this date; the same date is replaced."""
    listed = customers[customers["call_list"] == "call"]
    history = listed[["customer_id", "call_rank"]].assign(as_of=as_of)
    cursor.execute("DELETE FROM call_history WHERE as_of = %s", [as_of])
    copy_rows(cursor, "call_history", history)


def load_results(results: dict[str, Any], url: str) -> None:
    """Replace the results in one transaction; an error leaves the old ones."""
    check_results(results)
    as_of = results["stats"]["model"]["score_date"]
    # "with connect" commits at the end, or rolls everything back on an error
    with psycopg.connect(url) as connection, connection.cursor() as cursor:
        for name, table in results["tables"].items():
            replace_table(cursor, name, table)
        save_call_list(cursor, results["tables"]["customers"], as_of)
        cursor.execute(
            "INSERT INTO runs (status, as_of, stats, model_report, k_report) "
            "VALUES ('ok', %s, %s, %s, %s)",
            [as_of]
            + [Jsonb(results[key]) for key in ("stats", "model_report", "k_report")],
        )


def record_failure(step: str, error: BaseException, url: str) -> None:
    """Keep a trace of a failed run; the API goes on with the last good one."""
    text = f"{step}: {type(error).__name__}: {error}"
    with psycopg.connect(url) as connection:
        connection.execute(
            "INSERT INTO runs (status, error) VALUES ('failed', %s)", [text[:500]]
        )


def load_url() -> str:
    """Connection string of the results database (never in the repository)."""
    url = os.environ.get("LOAD_URL")
    if not url:
        raise SystemExit("Set LOAD_URL: see infra/make_env.sh")
    return url


def main() -> None:
    """Load the output files, then count the rows in the database."""
    url = load_url()
    load_results(read_results(), url)
    with psycopg.connect(url) as connection:
        for name in [*TABLES, "call_history", "customer_actions"]:
            query = sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(name))
            print(f"{name}: {connection.execute(query).fetchone()[0]:,} rows")


if __name__ == "__main__":
    main()
