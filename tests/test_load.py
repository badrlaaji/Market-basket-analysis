"""Tests for pipeline.load: outputs -> shop_results, all or nothing."""

import psycopg
import pytest

from pipeline import load
from tests.database import empty_results_database
from tests.sample import AS_OF, sample_results


@pytest.fixture
def url() -> str:
    """An empty results database."""
    return empty_results_database()


def rows(url: str, query: str) -> list[tuple]:
    """Result of one query."""
    with psycopg.connect(url) as connection:
        return connection.execute(query).fetchall()


def test_load_writes_every_table(url: str) -> None:
    results = sample_results()
    load.load_results(results, url)
    for table, frame in results["tables"].items():
        assert rows(url, f"SELECT count(*) FROM {table}") == [(len(frame),)], table
    assert rows(url, "SELECT status, as_of::text FROM runs") == [("ok", AS_OF)]
    # Lists, empty values and booleans arrive as such
    assert rows(url, "SELECT antecedent FROM rules WHERE lift = 4") == [(["A", "D"],)]
    assert rows(
        url, "SELECT usual_gap_days FROM customers WHERE customer_id = 102"
    ) == [(None,)]


def test_load_twice_has_no_duplicate(url: str) -> None:
    load.load_results(sample_results(), url)
    load.load_results(sample_results(), url)
    assert rows(url, "SELECT count(*) FROM customers") == [(6,)]
    assert rows(url, "SELECT count(*) FROM runs") == [(2,)]
    n_calls = rows(url, "SELECT count(*) FROM customers WHERE call_list = 'call'")
    assert rows(url, "SELECT count(*) FROM call_history") == n_calls


def test_failed_load_keeps_the_last_good_results(url: str) -> None:
    """The last table breaks: nothing of the new load is visible."""
    load.load_results(sample_results(), url)
    broken = sample_results()
    broken["tables"]["products"]["description"] = "NEW NAME"
    broken["tables"]["monthly_sales"]["revenue"] = None  # NOT NULL in the table
    with pytest.raises(psycopg.errors.NotNullViolation):
        load.load_results(broken, url)
    names = rows(url, "SELECT DISTINCT description FROM products")
    assert ("NEW NAME",) not in names and len(names) == 5
    assert rows(url, "SELECT count(*) FROM runs") == [(1,)]


def test_load_never_touches_the_merchant_actions(url: str) -> None:
    """Even when the customer has left the data."""
    load.load_results(sample_results(), url)
    with psycopg.connect(url) as connection:
        connection.execute(
            "INSERT INTO customer_actions (customer_id, status, as_of) "
            "VALUES (103, 'do_not_contact', '2011-12-10'), (999, 'called', '2011-12-10')"
        )
    load.load_results(sample_results(), url)
    query = "SELECT customer_id, status FROM customer_actions ORDER BY id"
    assert rows(url, query) == [(103, "do_not_contact"), (999, "called")]


def test_empty_results_are_refused(url: str) -> None:
    """An empty source must not empty the merchant's lists."""
    load.load_results(sample_results(), url)
    empty = sample_results()
    empty["tables"]["customers"] = empty["tables"]["customers"].iloc[:0]
    with pytest.raises(ValueError, match="customers"):
        load.load_results(empty, url)
    assert rows(url, "SELECT count(*) FROM customers") == [(6,)]


def test_failure_is_recorded(url: str) -> None:
    load.record_failure("etl", ValueError("too many rows removed"), url)
    assert rows(url, "SELECT status, error FROM runs") == [
        ("failed", "etl: ValueError: too many rows removed")
    ]
