"""A real PostgreSQL for the tests: TEST_DATABASE_URL, a database they may empty."""

import os
from pathlib import Path

import psycopg
import pytest

RESULTS_SQL = Path(__file__).resolve().parents[1] / "infra" / "db" / "results.sql"
_created: set[str] = set()


def database_url() -> str:
    """Connection string of the test database; without it, skip (but never in CI)."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        assert not os.environ.get("CI"), "TEST_DATABASE_URL is not set"
        pytest.skip("TEST_DATABASE_URL is not set: see infra/make_env.sh")
    # The tests erase its tables: never on a database with another name
    name = psycopg.conninfo.conninfo_to_dict(url)["dbname"]
    assert name.startswith("test"), f"{name} is not a test database"
    return url


def empty_results_database() -> str:
    """The tables of shop_results, empty; return the connection string."""
    url = database_url()
    with psycopg.connect(url) as connection:
        if url not in _created:  # once per test session, then only the rows
            connection.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
            connection.execute(RESULTS_SQL.read_text())
            _created.add(url)
        tables = connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        ).fetchall()
        for (table,) in tables:
            connection.execute(f"DELETE FROM {table}")
    return url
