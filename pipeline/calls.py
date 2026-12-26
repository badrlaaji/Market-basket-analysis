"""Who to call: one list per customer, ranked by money at stake.

Rules, not machine learning: each customer on a list can be explained by hand.
- call: orders regularly and is late on its own rhythm, or has a low chance of
  ordering again although an order was expected
- lost: silent for a year
- one_order: ordered on a single day, and never came back
"""

import numpy as np
import pandas as pd

LOST_AFTER_DAYS = 365  # no order for a year: a reactivation campaign, not a call
RHYTHM_ORDER_DAYS = 4  # under 4 order days, the usual gap is a guess
LATE_FACTOR = 2  # late: silent for more than 2 x the usual gap...
LATE_MIN_DAYS = 14  # ...and for 2 weeks at least
LOW_CHANCE = 0.3  # chance of ordering within 90 days
NEW_CUSTOMER_DAYS = 90  # a first order this recent is not a lost habit yet


def call_list(customers: pd.DataFrame) -> pd.Series:
    """call, lost, one_order, or None: nothing to do for this customer."""
    recency, gap = customers["recency"], customers["usual_gap_days"]
    order_days = customers["n_order_days"]
    once = order_days == 1
    lost = ~once & (recency > LOST_AFTER_DAYS)
    late = (
        (order_days >= RHYTHM_ORDER_DAYS)
        & (recency > LATE_FACTOR * gap)
        & (recency >= LATE_MIN_DAYS)
    )
    unlikely = (customers["proba_90d"] < LOW_CHANCE) & (recency > gap)
    names = np.select(
        [once & (recency >= NEW_CUSTOMER_DAYS), lost, ~once & (late | unlikely)],
        ["one_order", "lost", "call"],
        default="",
    )
    return pd.Series(names, index=customers.index, dtype=object).replace({"": None})


def add_call_lists(customers: pd.DataFrame) -> pd.DataFrame:
    """Add stake (12-month spend x (1 - chance)), call_list and the rank in the list."""
    out = customers.assign(
        stake=customers["spend_12m"] * (1 - customers["proba_90d"]),
        call_list=call_list(customers),
    )
    # Lost customers all have 0 at stake: the biggest past spenders first
    out = out.sort_values(["stake", "monetary_net"], ascending=False, kind="stable")
    rank = out.groupby("call_list").cumcount() + 1
    out["call_rank"] = rank.where(out["call_list"].notna()).astype("Int64")
    return out.reset_index(drop=True)


def build_customers(
    segments: pd.DataFrame, scores: pd.DataFrame, profiles: pd.DataFrame
) -> pd.DataFrame:
    """One row per customer: segment, score, rhythm, spend and call list."""
    scores = scores[["customer_id", "proba_90d", "monetary_net"]]
    customers = segments.merge(scores, on="customer_id").merge(
        profiles, on="customer_id"
    )
    return add_call_lists(customers)
