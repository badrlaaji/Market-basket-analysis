"""Customer card: why call, what to say, and the rhythm of the orders."""

from typing import Any

import pandas as pd

from api.products import recommend

OVERDUE_FACTOR = 1.5  # overdue: last order more than 1.5 x the usual gap ago
ROUGH_RHYTHM_DAYS = 4  # under 4 order days, the usual gap rests on 1 or 2 gaps
CARD_PRODUCTS = 3  # "What they usually buy"
CARD_OFFERS = 3  # patterns first; best sellers fill up to MIN_OFFERS
MIN_OFFERS = 2
MAX_REASONS = 3
SPEND_DROP = 0.3  # "spent less": at least 30 % below the 12 months before
SEASONAL_SHARE = 0.7  # "seasonal": 70 % of the order days in October-December
HIGH_RISK, MEDIUM_RISK = 0.3, 0.6  # chance of ordering within 90 days


def risk_level(chance: float) -> str:
    """Risk of leaving, from the chance itself: 13 % is high, whatever the others have."""
    return "high" if chance < HIGH_RISK else "medium" if chance < MEDIUM_RISK else "low"


def missed_orders(recency: int, gap: float | None) -> int:
    """Orders expected since the last one, on the customer's own rhythm."""
    return 0 if gap is None or pd.isna(gap) else int(recency // gap)


def rows_for(table: pd.DataFrame, customer_id: int) -> pd.DataFrame:
    """Rows of one customer in a table indexed by customer_id (maybe none)."""
    return table.loc[[customer_id]] if customer_id in table.index else table.iloc[:0]


def order_history(orders: pd.DataFrame, customer_id: int) -> list[dict[str, Any]]:
    """Amount of each order day, oldest first."""
    return rows_for(orders, customer_id)[["day", "amount"]].to_dict(orient="records")


def card_offers(
    data: dict[str, Any], customer_codes: list[str]
) -> list[dict[str, Any]]:
    """What to offer: products his favourite ones lead to, else best sellers.

    Best sellers are labelled as such: they are not a buying pattern.
    """
    names = data["names"]
    best, _ = recommend(data["rules"], names, customer_codes, CARD_OFFERS)
    offers = [
        {
            "stock_code": row.consequent,
            "description": row.consequent_name,
            "kind": "pattern",
            "confidence": row.confidence,
            "lift": row.lift,
            "because": [names.get(code, code) for code in row.antecedent],
        }
        for row in best.itertuples()
    ]
    taken = set(customer_codes) | {offer["stock_code"] for offer in offers}
    for row in data["products"].itertuples():  # sorted by n_invoices: best first
        if len(offers) >= MIN_OFFERS:
            break
        if row.stock_code not in taken:
            offers.append(
                {
                    "stock_code": row.stock_code,
                    "description": row.description,
                    "kind": "best_seller",
                    "confidence": None,
                    "lift": None,
                    "because": [],
                }
            )
    return offers


def card_products(
    products: pd.DataFrame, names: dict[str, str]
) -> list[dict[str, Any]]:
    """Usual products, those due for reorder first (last bought > 1.5 x their gap)."""
    gap = products["usual_gap_days"]
    products = products.assign(
        due=gap.notna() & (products["days_since"] > OVERDUE_FACTOR * gap)
    )
    products = products.sort_values(["due", "rank"], ascending=[False, True])
    return [
        {
            "stock_code": row.stock_code,
            "description": names.get(row.stock_code, row.stock_code),
            "n_orders": int(row.n_orders),
            "usual_gap_days": None
            if pd.isna(row.usual_gap_days)
            else float(row.usual_gap_days),
            "days_since": int(row.days_since),
            "due": bool(row.due),
        }
        for row in products.head(CARD_PRODUCTS).itertuples()
    ]


def usual_products(data: dict[str, Any], customer_id: int) -> list[dict[str, Any]]:
    """What the customer still buys (a lost product is listed apart), due ones first."""
    products = rows_for(data["customer_products"], customer_id)
    lost = rows_for(data["lost_products"], customer_id)
    kept = products[~products["stock_code"].isin(lost["stock_code"])]
    return card_products(kept, data["names"])


def ask_about(data: dict[str, Any], customer_id: int) -> str | None:
    """Name of the product to talk about first; None if none is known."""
    products = usual_products(data, customer_id)
    return products[0]["description"] if products else None


def risk_reasons(customer: pd.Series, n_due: int) -> list[str]:
    """Why the customer is on the list, in plain sentences (rules, not the model)."""
    reasons = []
    gap, recency = customer["usual_gap_days"], customer["recency"]
    to_call = customer["call_list"] == "call"
    if int(customer["n_order_days"]) == 1:
        reasons.append("Ordered only once.")
    elif pd.notna(gap) and (to_call or recency > OVERDUE_FACTOR * gap):
        reasons.append(
            f"Last order {int(recency)} days ago; usually orders every {gap:.0f} days."
        )
    now, before = customer["spend_12m"], customer["spend_prev_12m"]
    if before > 0 and now == 0:
        reasons.append(
            f"Nothing bought in the last 12 months (£{before:,.0f} the 12 months before)."
        )
    elif before > 0 and now < (1 - SPEND_DROP) * before:
        reasons.append(
            f"Spent {1 - now / before:.0%} less in the last 12 months than the 12 months before."
        )
    if n_due == 1:
        reasons.append("1 usual product is due for reorder.")
    elif n_due > 1:
        reasons.append(f"{n_due} usual products are due for reorder.")
    seasonal = customer["q4_share"] >= SEASONAL_SHARE
    if seasonal and customer["n_order_days"] >= ROUGH_RHYTHM_DAYS:
        reasons.append(
            "Most orders fall in October to December: a quiet summer can be normal."
        )
    return reasons[:MAX_REASONS]


def list_reason(customer: Any) -> str:
    """Why the customer is on a call list, in one sentence."""
    if customer.n_order_days == 1:
        return f"Ordered once, {customer.recency} days ago."
    if customer.call_list == "lost":
        return f"No order for {customer.recency} days, after £{customer.monetary_net:,.0f} of purchases."
    return (
        f"Silent for {customer.recency} days; "
        f"usually orders every {customer.usual_gap_days:.0f} days."
    )


def listed_customers(
    customers: pd.DataFrame, data: dict[str, Any]
) -> list[dict[str, Any]]:
    """Rows of a call list: the reason, what to ask about, the orders, the missing ones."""
    orders = data["orders"]
    by_customer = {
        customer_id: rows[["day", "amount"]].to_dict(orient="records")
        for customer_id, rows in orders[
            orders["customer_id"].isin(customers["customer_id"])
        ].groupby("customer_id")
    }
    rows = customers.assign(
        reason=[list_reason(row) for row in customers.itertuples()],
        missed_orders=[
            missed_orders(row.recency, row.usual_gap_days)
            for row in customers.itertuples()
        ],
        ask_about=[ask_about(data, i) for i in customers["customer_id"]],
        orders=[by_customer.get(i, []) for i in customers["customer_id"]],
    ).astype({"usual_gap_days": object})
    rows["usual_gap_days"] = rows["usual_gap_days"].where(
        rows["usual_gap_days"].notna(), None
    )
    return rows.to_dict(orient="records")


def customer_card(
    data: dict[str, Any], latest: pd.DataFrame, customer_id: int
) -> dict[str, Any] | None:
    """Everything the card shows for one customer; None if unknown."""
    found = data["customers"][data["customers"]["customer_id"] == customer_id]
    if found.empty:
        return None
    customer = found.iloc[0]
    gap = customer["usual_gap_days"]
    gap = None if pd.isna(gap) else float(gap)
    products = rows_for(data["customer_products"], customer_id)
    lost = rows_for(data["lost_products"], customer_id)
    usual = usual_products(data, customer_id)
    action = latest[latest["customer_id"] == customer_id]
    return {
        **customer.to_dict(),
        "usual_gap_days": gap,
        "risk_level": risk_level(customer["proba_90d"]),
        # An order is an order day: two invoices the same day are one visit
        "n_orders": int(customer["n_order_days"]),
        "average_order": float(customer["monetary_net"] / customer["n_order_days"]),
        "overdue": None
        if gap is None
        else bool(customer["recency"] > OVERDUE_FACTOR * gap),
        "rough_rhythm": int(customer["n_order_days"]) < ROUGH_RHYTHM_DAYS,
        "missed_orders": missed_orders(customer["recency"], gap),
        "status": None
        if action.empty
        else action[["status", "as_of"]].to_dict(orient="records")[0],
        "orders": order_history(data["orders_by_id"], customer_id),
        "reasons": risk_reasons(customer, sum(product["due"] for product in usual)),
        "products": usual,
        "lost_products": [
            {
                **row,
                "description": data["names"].get(row["stock_code"], row["stock_code"]),
            }
            for row in lost.to_dict(orient="records")
        ],
        "offers": card_offers(data, products["stock_code"].tolist()),
    }
