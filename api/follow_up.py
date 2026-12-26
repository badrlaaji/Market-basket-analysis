"""What happened after the calls: orders within 30 days, called or not.

A comparison, not a proof: the merchant chooses who to call. The customers called are
compared with their neighbours on the list, because the top of the list orders again
more often than its end, with or without a call.
"""

from math import sqrt
from typing import Any

import pandas as pd

WINDOW_DAYS = 30
NAMED_CUSTOMERS = 20
NEIGHBOURS = 3  # customers left alone per customer called, the next on the list
MIN_CUSTOMERS = 30  # below, a share is too rough to compare
UNDONE = "to_call"
DO_NOT_CONTACT = "do_not_contact"


def kept_actions(actions: pd.DataFrame) -> pd.DataFrame:
    """Last action of each customer at each date, without the undone ones."""
    last = actions.drop_duplicates(["customer_id", "as_of"], keep="last")
    return last[last["status"] != UNDONE]


def orders_after(starts: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    """starts (customer_id, as_of) + first order day and amount in the 30 days after."""
    joined = starts.merge(orders, on="customer_id")
    days = (pd.to_datetime(joined["day"]) - pd.to_datetime(joined["as_of"])).dt.days
    inside = joined[(days >= 0) & (days < WINDOW_DAYS)]
    totals = inside.groupby("customer_id").agg(
        ordered_on=("day", "min"), amount=("amount", "sum")
    )
    return starts.merge(totals, on="customer_id", how="left")


def summary(group: pd.DataFrame) -> dict[str, Any]:
    """Size of a group, customers who ordered, and what they spent."""
    return {
        "customers": len(group),
        "ordered": int(group["ordered_on"].notna().sum()),
        "revenue": float(group["amount"].sum()),
    }


def neighbours(complete: pd.DataFrame, left_alone: pd.DataFrame) -> pd.DataFrame:
    """The first customers left alone on each list, 3 per customer called."""
    n_called = complete.groupby("as_of").size()
    ranked = left_alone.sort_values(["as_of", "call_rank"])
    place = ranked.groupby("as_of").cumcount()
    near = ranked[place < NEIGHBOURS * ranked["as_of"].map(n_called).fillna(0)]
    return near.drop_duplicates("customer_id")[["customer_id", "as_of"]]


def clear_difference(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """True if the shares who ordered differ by more than chance (95 % interval)."""
    if min(a["customers"], b["customers"]) < MIN_CUSTOMERS:
        return False
    share_a, share_b = a["ordered"] / a["customers"], b["ordered"] / b["customers"]
    margin = 1.96 * sqrt(
        share_a * (1 - share_a) / a["customers"]
        + share_b * (1 - share_b) / b["customers"]
    )
    return abs(share_a - share_b) > margin


def follow_up(
    actions: pd.DataFrame, history: pd.DataFrame, orders: pd.DataFrame, as_of: str
) -> dict[str, Any]:
    """Customers called, against their neighbours on the list who were left alone."""
    actions = kept_actions(actions)
    called = actions[actions["status"] == "called"].sort_values("as_of")
    called = called.drop_duplicates("customer_id")[["customer_id", "as_of"]]
    age = (pd.Timestamp(as_of) - pd.to_datetime(called["as_of"])).dt.days
    complete = called[age >= WINDOW_DAYS]  # the 30 days are over

    alone = history[~history["customer_id"].isin(actions["customer_id"])]

    called_after = orders_after(complete, orders)
    outcomes = {
        "called": summary(called_after),
        "not_called": summary(orders_after(neighbours(complete, alone), orders)),
    }
    excluded = actions.loc[actions["status"] == DO_NOT_CONTACT, "customer_id"]
    named = called_after[
        called_after["ordered_on"].notna() & ~called_after["customer_id"].isin(excluded)
    ].sort_values("amount", ascending=False)
    return {
        "as_of": as_of,
        "window_days": WINDOW_DAYS,
        "waiting": len(called) - len(complete),
        **outcomes,
        "clear": clear_difference(outcomes["called"], outcomes["not_called"]),
        "customers": named.head(NAMED_CUSTOMERS)
        .rename(columns={"as_of": "called_on"})
        .to_dict(orient="records"),
    }
