"""Customer card: rhythm, favourite products and lost products of each customer.

Written by export.py: outputs/customer_profiles.parquet,
outputs/customer_products.parquet, outputs/lost_products.parquet,
outputs/customer_orders.parquet.
Rules, not machine learning: each figure can be checked by hand.
"""

from datetime import date, timedelta

import pandas as pd

TOP_PRODUCTS = 10  # per customer: 3 shown, 10 used as the basket for the offers
LOST_MIN_ORDERS = 3  # a habit needs at least 3 orders of the product
LOST_GAP_FACTOR = 2  # lost: not bought for more than 2 x its usual gap
LOST_PER_CUSTOMER = 3
YEAR_DAYS = 365  # "last 12 months" and "the 12 months before"
Q4_MONTHS = [10, 11, 12]  # October to December: the gift season


def reference_date(clean: pd.DataFrame) -> date:
    """Day after the last invoice: every "days ago" is counted from it."""
    return clean["invoice_date"].max().date() + timedelta(days=1)


def known_lines(clean: pd.DataFrame) -> pd.DataFrame:
    """Lines with a customer id (int), plus the day of the order."""
    lines = clean.dropna(subset=["customer_id"]).astype({"customer_id": "int64"})
    return lines.assign(day=lines["invoice_date"].dt.normalize())


def median_gap(days: pd.DataFrame, keys: list[str]) -> pd.Series:
    """Median number of days between consecutive distinct days, per key."""
    days = days.drop_duplicates([*keys, "day"]).sort_values([*keys, "day"])
    gaps = days.groupby(keys)["day"].diff().dt.days
    return gaps.groupby([days[key] for key in keys]).median()


def spend_between(
    lines: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp
) -> pd.Series:
    """Spend per customer on the days in [start, end)."""
    period = lines[(lines["day"] >= start) & (lines["day"] < end)]
    return (period["quantity"] * period["price"]).groupby(period["customer_id"]).sum()


def build_customer_profiles(clean: pd.DataFrame) -> pd.DataFrame:
    """Country, first order, order days, usual gap (median) and spend of each customer.

    The median resists one long break; the gap is empty below 2 order days.
    Spend over the last 12 months and the 12 before shows a customer slowing down;
    q4_share flags seasonal customers (most order days in October-December).
    """
    lines = known_lines(clean)
    ref_date = reference_date(clean)
    ref = pd.Timestamp(ref_date)
    year_ago = pd.Timestamp(ref_date - timedelta(days=YEAR_DAYS))
    two_years_ago = pd.Timestamp(ref_date - timedelta(days=2 * YEAR_DAYS))
    order_days = lines.drop_duplicates(["customer_id", "day"])
    in_q4 = order_days["day"].dt.month.isin(Q4_MONTHS)
    country = (
        lines.groupby(["customer_id", "country"])
        .size()
        .rename("n")
        .reset_index()
        .sort_values(["customer_id", "n", "country"], ascending=[True, False, True])
        .drop_duplicates("customer_id")
        .set_index("customer_id")["country"]
    )
    by_customer = lines.groupby("customer_id")
    profiles = pd.DataFrame(
        {
            "country": country,
            "first_order": by_customer["day"].min().dt.strftime("%Y-%m-%d"),
            "n_order_days": by_customer["day"].nunique(),
            "usual_gap_days": median_gap(lines, ["customer_id"]),
            "spend_12m": spend_between(lines, year_ago, ref),
            "spend_prev_12m": spend_between(lines, two_years_ago, year_ago),
            "q4_share": in_q4.groupby(order_days["customer_id"]).mean(),
        }
    )
    profiles[["spend_12m", "spend_prev_12m"]] = profiles[
        ["spend_12m", "spend_prev_12m"]
    ].fillna(0.0)  # no order in the period: nothing spent
    return profiles.rename_axis("customer_id").reset_index()


def build_customer_orders(clean: pd.DataFrame) -> pd.DataFrame:
    """Amount per customer and order day: the rhythm drawn on the screen."""
    lines = known_lines(clean)
    lines["amount"] = lines["quantity"] * lines["price"]
    orders = lines.groupby(["customer_id", "day"])["amount"].sum().reset_index()
    return orders.assign(day=orders["day"].dt.strftime("%Y-%m-%d"))


def build_customer_products(
    clean: pd.DataFrame, top: int = TOP_PRODUCTS
) -> pd.DataFrame:
    """Products of each customer: most orders first, then the most recent.

    With the usual gap between two orders of the product and the days since
    the last one: the card shows which ones are due for reorder.
    """
    lines = known_lines(clean)
    keys = ["customer_id", "stock_code"]
    products = (
        lines.groupby(["customer_id", "stock_code"])
        .agg(n_orders=("day", "nunique"), last_bought=("day", "max"))  # order days
        .join(median_gap(lines, keys).rename("usual_gap_days"))
        .reset_index()
        .sort_values(
            ["customer_id", "n_orders", "last_bought", "stock_code"],
            ascending=[True, False, False, True],
        )
    )
    products["rank"] = products.groupby("customer_id").cumcount() + 1
    products = products[products["rank"] <= top]
    ref = pd.Timestamp(reference_date(clean))
    products["days_since"] = (ref - products["last_bought"]).dt.days
    columns = ["customer_id", "rank", "stock_code", "n_orders", "usual_gap_days"]
    columns += ["days_since"]
    return products[columns].reset_index(drop=True)


def build_lost_products(
    clean: pd.DataFrame,
    ref_date: date,
    min_orders: int = LOST_MIN_ORDERS,
    factor: int = LOST_GAP_FACTOR,
    per_customer: int = LOST_PER_CUSTOMER,
) -> pd.DataFrame:
    """Products a customer bought regularly but no longer, while still ordering.

    Lost: bought on min_orders days or more, not bought for more than
    factor x its usual gap, and the customer ordered again after it.
    """
    lines = known_lines(clean)
    keys = ["customer_id", "stock_code"]
    # Order days, counted like customer_products: one number per product
    pairs = lines.groupby(keys).agg(
        n_orders=("day", "nunique"), last_bought=("day", "max")
    )
    pairs["usual_gap_days"] = median_gap(lines, keys)
    last_order = lines.groupby("customer_id")["day"].max()
    pairs = pairs.reset_index()
    pairs["days_since"] = (pd.Timestamp(ref_date) - pairs["last_bought"]).dt.days
    lost = pairs[
        (pairs["n_orders"] >= min_orders)
        & (pairs["days_since"] > factor * pairs["usual_gap_days"])
        & (pairs["customer_id"].map(last_order) > pairs["last_bought"])
    ]
    lost = lost.sort_values(
        ["customer_id", "n_orders", "days_since", "stock_code"],
        ascending=[True, False, True, True],
    )
    lost = lost.groupby("customer_id").head(per_customer)
    columns = ["customer_id", "stock_code", "n_orders", "usual_gap_days", "days_since"]
    return lost[columns].reset_index(drop=True)
