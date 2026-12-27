"""Call lists: who is left to call, once the merchant's actions are taken into account.

The lists themselves (who, why, in which order) are computed by the pipeline.
"""

from typing import Any

import numpy as np
import pandas as pd

from api.csv_export import to_csv

CALL_LISTS = ["call", "lost", "one_order"]
WEEKLY_CALLS = 25  # what one person can do in a week, 5 calls a day
# Days before a treated customer can be on a list again, on the dates of the data
COMES_BACK_AFTER = {"called": 30, "no_answer": 7}
# sort -> column, ascending; rank = most money at stake first (see pipeline/calls.py)
CALL_SORTS = {
    "rank": ("call_rank", True),
    "spent": ("monetary_net", False),
    "recent": ("recency", True),
}
DO_NOT_CONTACT = "do_not_contact"
HANDLED = ["called", "no_answer"]  # shown as done this week
CALLS_CSV = {
    "customer_id": "customer_id",
    "country": "country",
    "reason": "why",
    "recency": "last_order_days_ago",
    "stake": "money_at_stake",
    "spend_12m": "spent_12_months",
    "monetary_net": "spent_net",
    "proba_90d": "chance_90d",
}

# /at-risk: the first version of the lists, by chance only, kept for its users
HISTOGRAM_BINS = 20  # width 0.05
LOST_AFTER_DAYS = 365
NEW_CUSTOMER_DAYS = 90  # a first order this recent is not a lost habit yet
CALL_GROUPS = ["now", "lost", "one_order"]
# sort -> columns; ties (lost customers all have 0 at stake) by net spend
AT_RISK_SORTS = {"spend": ["monetary_net"], "stake": ["stake", "monetary_net"]}
AT_RISK_CSV = {  # API column -> CSV header (plain words for a spreadsheet)
    "customer_id": "customer_id",
    "call_group": "list",
    "segment_name": "group",
    "proba_90d": "chance_90d",
    "recency": "last_order_days_ago",
    "stake": "money_at_stake",
    "spend_12m": "spent_12_months",
    "monetary_net": "spent_net",
    "monetary": "spent_gross",
}
MONEY = ["money_at_stake", "spent_12_months", "spent_net", "spent_gross"]


def do_not_contact(latest: pd.DataFrame) -> set[int]:
    """Customers excluded from every list and every export."""
    return set(latest.loc[latest["status"] == DO_NOT_CONTACT, "customer_id"])


def hidden_customers(latest: pd.DataFrame, as_of: str) -> set[int]:
    """Customers not to call today: do not contact, or treated a short time ago."""
    since = (pd.Timestamp(as_of) - pd.to_datetime(latest["as_of"])).dt.days
    wait = latest["status"].map(COMES_BACK_AFTER)  # missing: no waiting time
    recent = set(latest.loc[since < wait, "customer_id"])
    return recent | do_not_contact(latest)


def without(customers: pd.DataFrame, hidden: set[int]) -> pd.DataFrame:
    """Customers minus the hidden ones."""
    return customers[~customers["customer_id"].isin(hidden)]


def week_progress(latest: pd.DataFrame, as_of: str) -> dict[str, int]:
    """Calls done since the last data, and calls left this week."""
    done = int(((latest["as_of"] == as_of) & (latest["status"] != "to_call")).sum())
    return {
        "target": WEEKLY_CALLS,
        "done": done,
        "left": max(0, WEEKLY_CALLS - done),
    }


def handled_this_week(latest: pd.DataFrame, as_of: str) -> list[dict[str, Any]]:
    """Customers called or tried since the last data (never the excluded ones)."""
    kept = latest[(latest["as_of"] == as_of) & latest["status"].isin(HANDLED)]
    return kept.to_dict(orient="records")


def call_page(
    customers: pd.DataFrame,
    latest: pd.DataFrame,
    as_of: str,
    name: str,
    segment: int | None = None,
    this_week: bool = False,
    sort: str = "rank",
) -> tuple[dict[str, Any], pd.DataFrame]:
    """One list, sorted, and the counts of the three lists."""
    visible = without(customers, hidden_customers(latest, as_of))
    visible = in_segment(visible, segment)
    sizes = visible["call_list"].value_counts()
    listed = visible[visible["call_list"] == name].sort_values("call_rank")
    totals = {
        "as_of": as_of,
        "counts": {key: int(sizes.get(key, 0)) for key in CALL_LISTS},
        "total": len(listed),
        "stake": float(listed["stake"].sum()),
        "week": week_progress(latest, as_of),
        "handled": handled_this_week(latest, as_of),
    }
    if this_week:
        listed = listed.head(totals["week"]["left"])
    column, ascending = CALL_SORTS[sort]
    return totals, listed.sort_values(column, ascending=ascending, kind="stable")


def calls_csv(customers: pd.DataFrame) -> str:
    """A call list as CSV text, money rounded to the penny."""
    table = customers[list(CALLS_CSV)].rename(columns=CALLS_CSV)
    money = {column: 2 for column in MONEY if column in table}
    return to_csv(table.round({"chance_90d": 2, **money}))


def call_group(recency: pd.Series, order_days: pd.Series) -> pd.Series:
    """one_order: a single order day; lost: none for a year; now: worth a call today.

    Order days, not invoices: two invoices on the same day are one visit.
    """
    group = np.where(recency > LOST_AFTER_DAYS, "lost", "now")
    return pd.Series(np.where(order_days == 1, "one_order", group), index=recency.index)


def in_segment(scores: pd.DataFrame, segment: int | None) -> pd.DataFrame:
    """Customers of one segment, or all of them when segment is None."""
    return scores if segment is None else scores[scores["segment"] == segment]


def at_risk(
    scores: pd.DataFrame,
    threshold: float,
    top: int,
    segment: int | None = None,
    sort: str = "spend",
    group: str | None = None,
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Customers with proba_90d < threshold, by net spend or money at stake.

    Also returns totals over all of them: count, net spend (purchases minus
    cancellations) and orders, and how many fall in each call group (for the tabs).
    """
    risky = in_segment(scores, segment)
    new = (risky["call_group"] == "one_order") & (risky["recency"] < NEW_CUSTOMER_DAYS)
    risky = risky[(risky["proba_90d"] < threshold) & ~new]
    counts = risky["call_group"].value_counts()
    groups = {name: int(counts.get(name, 0)) for name in CALL_GROUPS}
    if group is not None:
        risky = risky[risky["call_group"] == group]
    risky = risky.sort_values(AT_RISK_SORTS[sort], ascending=False, kind="stable")
    totals = {
        "total": len(risky),
        "revenue_at_risk": float(risky["monetary_net"].sum()),
        "orders": int(risky["frequency"].sum()),
        "groups": groups,
    }
    return totals, risky.head(top)


def proba_histogram(scores: pd.DataFrame, segment: int | None = None) -> pd.DataFrame:
    """Customers and net spend per probability bin [k/20, (k+1)/20)."""
    scores = in_segment(scores, segment)
    # proba 1.0 would get bin 20: kept in the last bin
    bins = (scores["proba_90d"] * HISTOGRAM_BINS).astype(int)
    bins = np.minimum(bins, HISTOGRAM_BINS - 1)
    table = (
        scores.groupby(bins)
        .agg(n_customers=("customer_id", "size"), monetary_net=("monetary_net", "sum"))
        .reindex(range(HISTOGRAM_BINS), fill_value=0)
    )
    table["start"] = table.index / HISTOGRAM_BINS
    table["end"] = (table.index + 1) / HISTOGRAM_BINS
    return table.reset_index(drop=True)


def at_risk_csv(customers: pd.DataFrame) -> str:
    """At-risk customers as CSV text, money rounded to the penny."""
    table = customers[list(AT_RISK_CSV)].rename(columns=AT_RISK_CSV)
    return to_csv(table.round({"chance_90d": 4} | dict.fromkeys(MONEY, 2)))
