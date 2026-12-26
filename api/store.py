"""Results database: the results in memory, the merchant's actions on each request.

The results change once per pipeline run: they are read once, then again when a new
run appears (checked every 30 seconds at most). The actions change at each click:
they are always read from the database.
"""

import logging
import os
import threading
import time
from typing import Any

import pandas as pd
import psycopg
from fastapi import HTTPException

from api import calls, products, segments

RELOAD_SECONDS = 30
CONNECT_TIMEOUT = 3
# Table -> order of its rows (a table has no order of its own)
TABLES = {
    "customers": "customer_id",
    "customer_orders": "customer_id, day",
    "customer_products": "customer_id, rank",
    "lost_products": "customer_id, n_orders DESC, stock_code",
    "products": "n_invoices DESC, stock_code",
    "rules": "lift DESC, confidence DESC, antecedent, consequent",
    "segments": "segment",
    "segment_top_products": "segment, rank",
    "segment_transitions": "segment_before, segment_now",
    "monthly_sales": "month",
    "call_history": "as_of, call_rank",
}
LAST_OK_RUN = "SELECT max(id) FROM runs WHERE status = 'ok'"

logger = logging.getLogger("uvicorn.error")
_lock = threading.Lock()
_loaded: dict[str, Any] = {"run_id": None, "checked": 0.0, "data": None}


def connect() -> psycopg.Connection:
    """Connection to shop_results; RESULTS_URL is never in the repository."""
    url = os.environ.get("RESULTS_URL")
    if not url:
        raise SystemExit("Set RESULTS_URL: see infra/make_env.sh")
    return psycopg.connect(url, connect_timeout=CONNECT_TIMEOUT)


def read_table(connection: psycopg.Connection, name: str) -> pd.DataFrame:
    """One table as a DataFrame, dates as "2011-12-10"."""
    # name and order come from TABLES above, never from a request
    cursor = connection.execute(f"SELECT * FROM {name} ORDER BY {TABLES[name]}")
    columns = [column.name for column in cursor.description]
    table = pd.DataFrame(cursor.fetchall(), columns=columns)
    for column in cursor.description:
        if column.type_code == psycopg.adapters.types["date"].oid:
            table[column.name] = table[column.name].astype(str)
    return table


def build_data(tables: dict[str, pd.DataFrame], run: dict[str, Any]) -> dict[str, Any]:
    """Tables -> what the endpoints read, computed once per run."""
    names = dict(
        zip(tables["products"]["stock_code"], tables["products"]["description"])
    )
    rules = products.add_names(tables["rules"], names)
    customers = tables["customers"].merge(
        tables["segments"][["segment", "segment_name"]], on="segment", how="left"
    )
    customers["call_group"] = calls.call_group(
        customers["recency"], customers["n_order_days"]
    )
    return {
        "as_of": run["as_of"],
        "stats": run["stats"],
        "model": run["model_report"],
        "k_report": run["k_report"],
        "rules": rules,
        "scenarios": products.basket_scenarios(rules),
        "products": tables["products"],
        "names": names,
        "customers": customers,
        "profiles": segments.segment_profiles(tables["segments"], customers),
        "grid": segments.rfm_grid(customers),
        "band_revenue": segments.revenue_by_band(customers),
        "top_products": tables["segment_top_products"],
        "transitions": tables["segment_transitions"],
        "timeline": tables["monthly_sales"],
        "call_history": tables["call_history"],
        "orders": tables["customer_orders"],
        # Customer card: indexed by customer for a fast lookup per click
        "orders_by_id": tables["customer_orders"].set_index("customer_id"),
        "customer_products": tables["customer_products"].set_index("customer_id"),
        "lost_products": tables["lost_products"].set_index("customer_id"),
    }


def refresh() -> None:
    """Load the last good run if it is not the one in memory."""
    with connect() as connection:
        # One snapshot for all the tables, even if a load ends in the meantime
        connection.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        run_id = connection.execute(LAST_OK_RUN).fetchone()[0]
        if run_id is not None and run_id != _loaded["run_id"]:
            row = connection.execute(
                "SELECT as_of::text, stats, model_report, k_report FROM runs WHERE id = %s",
                [run_id],
            ).fetchone()
            run = dict(zip(["as_of", "stats", "model_report", "k_report"], row))
            tables = {name: read_table(connection, name) for name in TABLES}
            _loaded.update(data=build_data(tables, run), run_id=run_id)
    _loaded["checked"] = time.monotonic()


def refresh_if_needed() -> None:
    """Look for a new run from time to time; keep the last results if it fails."""
    fresh = time.monotonic() - _loaded["checked"] < RELOAD_SECONDS
    if fresh and _loaded["data"] is not None:
        return
    if _lock.acquire(blocking=_loaded["data"] is None):  # one request reloads, not all
        try:
            refresh()
        except psycopg.Error as error:
            _loaded["checked"] = time.monotonic()
            logger.warning("Results not refreshed: %s", type(error).__name__)
        finally:
            _lock.release()


def forget() -> None:
    """Drop the results in memory (API shutdown, tests)."""
    _loaded.update(run_id=None, checked=0.0, data=None)


def loaded_data() -> dict[str, Any] | None:
    """Results in memory, or None before the first pipeline run."""
    refresh_if_needed()
    return _loaded["data"]


def current_data() -> dict[str, Any]:
    """Results of the last good run (FastAPI dependency)."""
    data = loaded_data()
    if data is None:
        raise HTTPException(503, "No results yet: run the pipeline, then try again.")
    return data


def latest_actions() -> pd.DataFrame:
    """Last action of each customer (FastAPI dependency).

    No fallback if the database is down: a list without the statuses could name a
    customer who asked not to be contacted.
    """
    return read_actions(
        "SELECT DISTINCT ON (customer_id) customer_id, status, as_of::text "
        "FROM customer_actions ORDER BY customer_id, id DESC"
    )


def all_actions() -> pd.DataFrame:
    """Every action, oldest first (FastAPI dependency)."""
    return read_actions(
        "SELECT customer_id, status, as_of::text FROM customer_actions ORDER BY id"
    )


def read_actions(query: str) -> pd.DataFrame:
    """Actions as a DataFrame with its 3 columns, even when there is none."""
    with connect() as connection:
        rows = connection.execute(query).fetchall()
    return pd.DataFrame(rows, columns=["customer_id", "status", "as_of"])


def add_action(customer_id: int, status: str, as_of: str) -> None:
    """Add one action; the past ones are never changed."""
    with connect() as connection:
        connection.execute(
            "INSERT INTO customer_actions (customer_id, status, as_of) "
            "VALUES (%s, %s, %s)",
            [customer_id, status, as_of],
        )


def last_runs(limit: int = 10) -> list[dict[str, Any]]:
    """Last pipeline runs, newest first, failures included."""
    with connect() as connection:
        rows = connection.execute(
            "SELECT finished_at, status, as_of::text, error FROM runs "
            "ORDER BY id DESC LIMIT %s",
            [limit],
        ).fetchall()
    return [dict(zip(["finished_at", "status", "as_of", "error"], row)) for row in rows]
