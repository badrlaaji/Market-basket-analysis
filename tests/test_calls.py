"""Tests for pipeline.calls: who to call, in which list, in which order."""

import pandas as pd
import pytest

from pipeline.calls import add_call_lists, build_customers


def customer(**changes: float | None) -> dict:
    """A regular customer: 10 order days, every 10 days, ordered 5 days ago."""
    base = {
        "customer_id": 1,
        "n_order_days": 10,
        "usual_gap_days": 10.0,
        "recency": 5,
        "proba_90d": 0.8,
        "spend_12m": 100.0,
        "monetary_net": 200.0,
    }
    return base | changes


def call_list(**changes: float | None) -> str | None:
    """The list of one customer."""
    table = pd.DataFrame([customer(**changes)]).astype({"usual_gap_days": "float64"})
    return add_call_lists(table)["call_list"].iloc[0]


def test_regular_customer_on_time_is_in_no_list() -> None:
    assert call_list() is None


def test_regular_late_on_its_rhythm_is_called_even_with_a_good_chance() -> None:
    """16029 case: orders every 8 days, silent for 39, model says 93 %."""
    assert call_list(usual_gap_days=8.0, recency=39, proba_90d=0.93) == "call"


def test_two_weeks_of_silence_at_least() -> None:
    """A customer who orders every 4 days is not late after 10 days."""
    assert call_list(usual_gap_days=4.0, recency=10) is None
    assert call_list(usual_gap_days=4.0, recency=14) == "call"


def test_rhythm_needs_four_order_days() -> None:
    """With 3 order days the rhythm is a guess: lateness alone is not enough."""
    assert call_list(n_order_days=3, recency=60) is None


def test_low_chance_is_called_only_once_an_order_is_expected() -> None:
    assert call_list(proba_90d=0.2, usual_gap_days=60.0, recency=40) is None
    assert call_list(proba_90d=0.2, usual_gap_days=60.0, recency=70) == "call"


def test_silent_for_a_year_is_lost() -> None:
    assert call_list(recency=365) == "call"
    assert call_list(recency=366) == "lost"


def test_one_order_day_only() -> None:
    """A first order is not a lost habit before 90 days."""
    one = {"n_order_days": 1, "usual_gap_days": None, "proba_90d": 0.1}
    assert call_list(**one, recency=30) is None
    assert call_list(**one, recency=90) == "one_order"
    assert call_list(**one, recency=700) == "one_order"


def test_rank_by_money_at_stake_then_by_spend() -> None:
    """Stake = 12-month spend x (1 - chance); lost customers all have 0."""
    rows = [
        customer(customer_id=1, recency=60, spend_12m=100.0, proba_90d=0.5),
        customer(customer_id=2, recency=60, spend_12m=1000.0, proba_90d=0.9),
        customer(customer_id=3, recency=400, spend_12m=0.0, monetary_net=10.0),
        customer(customer_id=4, recency=60, spend_12m=80.0, proba_90d=0.1),
        customer(customer_id=5, recency=400, spend_12m=0.0, monetary_net=90.0),
        customer(customer_id=6),
    ]
    out = add_call_lists(pd.DataFrame(rows)).set_index("customer_id")
    assert out["stake"].loc[[1, 2, 4]].tolist() == pytest.approx([50.0, 100.0, 72.0])
    assert out["call_rank"].loc[[2, 4, 1]].tolist() == [1, 2, 3]
    assert out["call_rank"].loc[[5, 3]].tolist() == [1, 2]
    assert pd.isna(out["call_rank"].loc[6])


def test_build_customers_joins_the_three_outputs() -> None:
    """One row per customer: segments + scores + profile + call list."""
    segments = pd.DataFrame(
        {
            "customer_id": [1], "recency": [60], "frequency": [12],
            "monetary": [250.0], "segment": [2],
        }
    )  # fmt: skip
    scores = pd.DataFrame(
        {
            "customer_id": [1], "proba_90d": [0.5], "segment": [2],
            "monetary": [250.0], "monetary_net": [200.0],
        }
    )  # fmt: skip
    profiles = pd.DataFrame(
        {
            "customer_id": [1], "country": ["France"], "first_order": ["2010-01-04"],
            "n_order_days": [10], "usual_gap_days": [10.0], "spend_12m": [100.0],
            "spend_prev_12m": [150.0], "q4_share": [0.2],
        }
    )  # fmt: skip
    row = build_customers(segments, scores, profiles).to_dict("records")[0]
    assert (row["segment"], row["frequency"], row["monetary_net"]) == (2, 12, 200.0)
    assert (row["call_list"], row["call_rank"], row["stake"]) == ("call", 1, 50.0)
