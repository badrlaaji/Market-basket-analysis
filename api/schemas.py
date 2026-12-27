"""Pydantic schemas: the /recommend body and every response of the API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_BASKET = 50  # products per basket
MAX_K = 20  # recommendations per request


class Health(BaseModel):
    status: Literal["ok", "empty"]  # empty: no pipeline run yet
    as_of: str | None  # day after the last sale
    rules: int
    products: int
    customers: int


class Run(BaseModel):
    finished_at: datetime
    status: Literal["ok", "failed"]
    as_of: str | None
    error: str | None  # failed runs only; the last good results are kept


class Rule(BaseModel):
    antecedent: list[str]  # stock codes, sorted
    antecedent_names: list[str]
    consequent: str
    consequent_name: str
    support: float
    confidence: float
    lift: float
    same_range: bool  # the names share 2 words or more: an obvious pair


class RulesPage(BaseModel):
    total: int  # rules matching the filters, before the limit
    rules: list[Rule]


class Product(BaseModel):
    stock_code: str
    description: str
    n_invoices: int
    in_rules: bool  # True if the product appears in at least one rule


class BasketIn(BaseModel):
    items: list[str] = Field(max_length=MAX_BASKET)  # stock codes
    k: int = Field(default=5, ge=1, le=MAX_K)


class Recommendation(BaseModel):
    stock_code: str
    description: str
    lift: float
    confidence: float  # P(product | basket)
    support: float
    base_rate: float  # P(product) in all baskets = confidence / lift
    because: list[str]  # antecedent of the rule with the highest lift


class Recommendations(BaseModel):
    recommendations: list[Recommendation]
    unknown_codes: list[str]  # ignored: not in the products


class Scenario(BaseModel):
    items: list[str]  # stock codes of an antecedent with 2+ products
    names: list[str]
    n_rules: int  # rules that start from exactly this basket


class SegmentProduct(BaseModel):
    rank: int
    stock_code: str
    description: str
    customer_share: float  # share of the segment's customers who bought it
    preference: float  # share in the segment's purchases / share in all purchases


class BandRevenue(BaseModel):
    frequency_band: str  # "1", "2", "3-4", "5-9" or "10+" invoices
    n_customers: int
    revenue: float


class SegmentProfile(BaseModel):
    segment: int
    segment_name: str
    n_customers: int
    customer_share: float  # n_customers / all customers
    revenue_share: float  # segment revenue / revenue of all customers
    recency_mean: float
    frequency_mean: float
    monetary_mean: float
    recency_median: float
    frequency_median: float
    monetary_median: float
    # Mean percentile rank of the customers (0-100, higher = better)
    score_recency: float
    score_frequency: float
    score_monetary: float
    score_basket: float
    score_repurchase: float
    top_products: list[SegmentProduct]
    revenue_by_band: list[BandRevenue]


class MapPoint(BaseModel):
    recency: int
    frequency: int
    monetary: float
    segment: int


class GridCell(BaseModel):
    recency_quintile: int  # 1 = most recent fifth of the customers
    recency_min: int  # days, range of the quintile
    recency_max: int
    frequency_band: str
    n_customers: int
    top_segment: int | None  # most common segment in the cell (None if empty)


class KScore(BaseModel):
    k: int
    silhouette: float


class KReport(BaseModel):
    k: int  # number of segments kept
    metric: str
    scores: list[KScore]


class Flow(BaseModel):
    segment_before: int  # -1: no purchase before date_before (new customer)
    segment_now: int
    n_customers: int


class Transitions(BaseModel):
    date_before: str  # segments computed with the purchases before this date
    date_now: str  # reference date of the current segments
    flows: list[Flow]


class Month(BaseModel):
    month: str  # "2011-11"
    revenue: float
    n_invoices: int
    n_customers: int
    complete: bool  # False: the data covers only part of the month


class ModelMetrics(BaseModel):
    train_date: str
    test_date: str
    score_date: str
    horizon_days: int
    n_train: int
    n_test: int
    positive_rate_train: float
    positive_rate_test: float
    pr_auc_model: float
    roc_auc_model: float
    pr_auc_baseline: float
    roc_auc_baseline: float
    mean_proba_test: float


class CurvePoint(BaseModel):
    x: float
    y: float


class CurvePair(BaseModel):
    model: list[CurvePoint]
    baseline: list[CurvePoint]


class CalibrationBin(BaseModel):
    proba_mean: float  # mean predicted probability in the decile
    rate: float  # share of these customers who did buy again
    n: int
    ci95: float  # half-width of the 95 % interval of rate


class Importance(BaseModel):
    feature: str
    importance: float  # gain, sum = 1


class ModelReport(BaseModel):
    metrics: ModelMetrics
    pr: CurvePair  # x = recall, y = precision
    roc: CurvePair  # x = false positive rate, y = true positive rate
    calibration: list[CalibrationBin]
    importances: list[Importance]


class Quality(BaseModel):
    raw_rows: int
    removed: dict[str, int]  # rows removed by each cleaning rule, in order
    clean_rows: int
    clean_rows_without_customer: int  # kept for baskets, not for customers


class Stats(BaseModel):
    raw_rows: int
    clean_rows: int
    invoices: int
    customers: int
    products: int
    rules: int
    products_in_rules: int
    first_date: str
    last_date: str
    quality: Quality | None = None  # None: outputs written before the report existed
    model: ModelMetrics


# now: orders on 2+ days, the last within a year; lost: none for a year; one_order: 1 day
CallGroup = Literal["now", "lost", "one_order"]


class AtRiskCustomer(BaseModel):
    customer_id: int
    proba_90d: float
    segment: int
    segment_name: str
    monetary: float  # gross: purchases only (as in the segments)
    monetary_net: float  # gross + cancellations: default sort of /at-risk
    recency: int  # days since the last order, at the reference date
    spend_12m: float  # purchases in the last 12 months
    stake: float  # money at stake = spend_12m x (1 - proba_90d)
    call_group: CallGroup


class AtRiskPage(BaseModel):
    total: int  # customers below the threshold, before the limit
    revenue_at_risk: float  # their total net spend over the 2 years of data
    orders: (
        int  # their total number of orders (invoices): net spend / orders = order value
    )
    groups: dict[CallGroup, int]  # customers per call group, before the group filter
    customers: list[AtRiskCustomer]


class HistogramBin(BaseModel):
    start: float  # probability bin [start, end)
    end: float
    n_customers: int
    monetary_net: float


class CardProduct(BaseModel):
    stock_code: str
    description: str
    n_orders: int  # orders of the customer with this product
    usual_gap_days: float | None  # median days between two orders of it; None: once
    days_since: int  # days since the customer last bought it
    due: bool  # days_since > 1.5 x usual gap: time to reorder


class LostProduct(BaseModel):
    stock_code: str
    description: str
    n_orders: int
    usual_gap_days: float  # median days between two orders of the product
    days_since: int  # days since the customer last bought it


class Offer(BaseModel):
    stock_code: str
    description: str
    kind: Literal["pattern", "best_seller"]  # best seller: not a buying pattern
    confidence: float | None  # pattern only: P(product | his products)
    lift: float | None
    because: list[str]  # names of the products that lead to it (pattern only)


# What the merchant did; no other field, and no free note, on purpose
Status = Literal["to_call", "called", "no_answer", "do_not_contact"]
CallList = Literal["call", "lost", "one_order"]


class StatusIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status


class CustomerStatus(BaseModel):
    status: Status
    as_of: str  # date of the data when it was recorded


class HandledCustomer(CustomerStatus):
    customer_id: int


class OrderDay(BaseModel):
    day: str
    amount: float


class CallCustomer(BaseModel):
    customer_id: int
    country: str
    segment: int
    segment_name: str
    reason: str  # why on the list, in one sentence
    ask_about: str | None  # product to talk about first
    recency: int
    usual_gap_days: float | None
    missed_orders: int  # orders expected since the last one, at the usual rhythm
    proba_90d: float
    stake: float
    spend_12m: float
    monetary_net: float
    orders: list[OrderDay]  # oldest first


class Week(BaseModel):
    target: int
    done: int  # customers treated since the last data
    left: int


class CallPage(BaseModel):
    as_of: str
    total: int  # customers of the list, before the limit
    stake: float  # their total money at stake
    counts: dict[CallList, int]
    week: Week
    handled: list[HandledCustomer]  # called or tried since the last data
    customers: list[CallCustomer]


class Outcome(BaseModel):
    customers: int
    ordered: int  # at least one order within the window
    revenue: float


class OrderAfterCall(BaseModel):
    customer_id: int
    called_on: str
    ordered_on: str
    amount: float  # orders within the window


class FollowUp(BaseModel):
    as_of: str
    window_days: int
    waiting: int  # called too recently to conclude
    called: Outcome
    not_called: Outcome  # the next on the same lists, left alone: 3 per call
    clear: bool  # False: the difference can be luck
    customers: list[OrderAfterCall]


class CustomerCard(BaseModel):
    customer_id: int
    segment: int
    segment_name: str
    country: str
    first_order: str  # "2010-03-08"
    n_orders: int  # distinct invoices
    n_order_days: int  # distinct days with an order
    recency: int  # days since the last order
    usual_gap_days: float | None  # median gap between order days; None: 1 day only
    overdue: bool | None  # recency > 1.5 x usual gap; None without a rhythm
    rough_rhythm: bool  # fewer than 4 order days: the gap is a rough guide
    proba_90d: float
    risk_level: Literal["high", "medium", "low"]  # chance under 30 %, 60 %, or more
    monetary: float
    monetary_net: float
    stake: float
    spend_12m: float  # purchases in the last 12 months
    spend_prev_12m: float  # purchases in the 12 months before
    call_group: CallGroup
    call_list: CallList | None  # None: nothing to do for now
    status: CustomerStatus | None  # last action of the merchant
    missed_orders: int
    orders: list[OrderDay]  # oldest first
    reasons: list[str]  # why on the list: plain sentences from simple rules
    average_order: float  # net spend / orders
    products: list[CardProduct]  # what they usually buy (top 3)
    lost_products: list[LostProduct]
    offers: list[Offer]
