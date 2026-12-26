"""Tests for api.follow_up: what happened after the calls."""

import pandas as pd

from api.follow_up import clear_difference, follow_up


def actions(*rows: tuple[int, str, str]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["customer_id", "status", "as_of"])


def history(*rows: tuple[str, int]) -> pd.DataFrame:
    """Call lists, in the order of the rows."""
    table = pd.DataFrame(rows, columns=["as_of", "customer_id"])
    return table.assign(call_rank=range(1, len(table) + 1))


def orders(*rows: tuple[int, str, float]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["customer_id", "day", "amount"])


LISTED = history(*[("2011-10-01", c) for c in [1, 2, 3, 4, 5]])


def test_orders_within_30_days_of_the_call_count() -> None:
    """1 ordered twice in the window; 2 ordered too late; before the call: no."""
    report = follow_up(
        actions((1, "called", "2011-10-01"), (2, "called", "2011-10-01")),
        LISTED,
        orders(
            (1, "2011-09-30", 999.0),
            (1, "2011-10-01", 10.0),
            (1, "2011-10-30", 5.0),
            (1, "2011-10-31", 999.0),
            (2, "2011-11-15", 999.0),
        ),
        "2011-12-10",
    )
    assert report["called"] == {"customers": 2, "ordered": 1, "revenue": 15.0}


def test_compared_with_listed_customers_nobody_called() -> None:
    """Same weeks, never called: 3, 4 and 5; only 3 ordered by itself."""
    report = follow_up(
        actions((1, "called", "2011-10-01"), (2, "no_answer", "2011-10-01")),
        LISTED,
        orders((3, "2011-10-10", 40.0), (2, "2011-10-12", 8.0)),
        "2011-12-10",
    )
    # 2 was tried, without an answer: neither called nor left alone
    assert report["not_called"] == {"customers": 3, "ordered": 1, "revenue": 40.0}


def test_recent_calls_wait_for_their_30_days() -> None:
    report = follow_up(
        actions((1, "called", "2011-12-03")), LISTED, orders(), "2011-12-10"
    )
    assert report["waiting"] == 1
    assert report["called"]["customers"] == 0
    assert report["not_called"]["customers"] == 0  # nothing to compare yet


def test_undone_call_does_not_count() -> None:
    report = follow_up(
        actions((1, "called", "2011-10-01"), (1, "to_call", "2011-10-01")),
        LISTED,
        orders((1, "2011-10-02", 10.0)),
        "2011-12-10",
    )
    assert report["called"]["customers"] == 0


def test_a_customer_called_twice_counts_once() -> None:
    """The first call opens the window; one row per customer."""
    report = follow_up(
        actions((1, "called", "2011-10-01"), (1, "called", "2011-11-05")),
        LISTED,
        orders((1, "2011-10-02", 10.0), (1, "2011-11-06", 20.0)),
        "2011-12-10",
    )
    assert report["called"] == {"customers": 1, "ordered": 1, "revenue": 10.0}


def test_customers_who_ordered_are_named_except_do_not_contact() -> None:
    report = follow_up(
        actions(
            (1, "called", "2011-10-01"),
            (2, "called", "2011-10-01"),
            (2, "do_not_contact", "2011-10-08"),
        ),
        LISTED,
        orders((1, "2011-10-05", 10.0), (2, "2011-10-05", 30.0)),
        "2011-12-10",
    )
    assert report["called"]["ordered"] == 2  # still counted in the totals
    assert report["customers"] == [
        {"customer_id": 1, "called_on": "2011-10-01", "ordered_on": "2011-10-05",
         "amount": 10.0}
    ]  # fmt: skip


def test_compared_with_the_next_customers_of_the_list_only() -> None:
    """3 neighbours per call: the end of a long list orders less by itself.

    Measured on the past, when nobody was called: 40 % of the 25 first customers
    ordered within 30 days, 23 % of the 936 others. Against the whole list, calls
    that never took place would have looked useful.
    """
    long_list = history(*[("2011-10-01", c) for c in range(1, 101)])
    report = follow_up(
        actions((1, "called", "2011-10-01"), (2, "called", "2011-10-01")),
        long_list,
        orders((8, "2011-10-05", 5.0), (9, "2011-10-05", 7.0)),
        "2011-12-10",
    )
    assert report["not_called"] == {"customers": 6, "ordered": 1, "revenue": 5.0}


def outcome(customers: int, ordered: int) -> dict:
    return {"customers": customers, "ordered": ordered, "revenue": 0.0}


def test_small_groups_are_not_a_result() -> None:
    """40 % of 25 against 33 % of 75 can be luck; 40 % against 20 % of 400 is not."""
    assert not clear_difference(outcome(25, 10), outcome(75, 25))
    assert clear_difference(outcome(400, 160), outcome(400, 80))
    assert not clear_difference(outcome(0, 0), outcome(0, 0))
    # 2 out of 2 is not a certainty
    assert not clear_difference(outcome(2, 2), outcome(6, 0))
