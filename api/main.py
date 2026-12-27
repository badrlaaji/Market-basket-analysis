"""FastAPI app: the pipeline results, and what the merchant does with them.

Run from the repository root: uvicorn api.main:app --reload
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal

import pandas as pd
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from api import calls, products, segments, store
from api.card import customer_card, list_reason, listed_customers
from api.follow_up import follow_up
from api.schemas import (
    AtRiskCustomer,
    AtRiskPage,
    BandRevenue,
    BasketIn,
    CallGroup,
    CallList,
    CallPage,
    CustomerCard,
    CustomerStatus,
    Flow,
    FollowUp,
    GridCell,
    Health,
    HistogramBin,
    KReport,
    MapPoint,
    ModelReport,
    Month,
    Product,
    Recommendation,
    Recommendations,
    Rule,
    RulesPage,
    Run,
    Scenario,
    SegmentProduct,
    SegmentProfile,
    Stats,
    StatusIn,
    Transitions,
)

MAX_LIMIT = 500
RULES_MAX_LIMIT = 2_000  # all rules fit (1,166): the /rules chart needs them all
MAP_MAX_POINTS = 6_000  # all customers fit (5,852)

# Results of the last pipeline run, and last action of each customer
Data = Annotated[dict[str, Any], Depends(store.current_data)]
LatestActions = Annotated[pd.DataFrame, Depends(store.latest_actions)]


def contactable_customers(data: Data, latest: LatestActions) -> pd.DataFrame:
    """Customers a list or an export may name: never a "do not contact" one."""
    return calls.without(data["customers"], calls.do_not_contact(latest))


Contactable = Annotated[pd.DataFrame, Depends(contactable_customers)]

# Filters shared by /rules and /rules/export
MinConfidence = Annotated[float, Query(ge=0, le=1)]
MinLift = Annotated[float, Query(ge=0)]
ProductText = Annotated[str | None, Query(max_length=100)]
RuleSort = Literal["lift", "confidence", "support"]
Segment = Annotated[int | None, Query(ge=0)]  # None: every segment
# Filters shared by /at-risk and /at-risk/export
Threshold = Annotated[float, Query(ge=0, le=1)]
AtRiskSort = Literal["spend", "stake"]  # stake = 12-month spend x (1 - chance)
ListName = Annotated[CallList, Query(alias="list")]
CallSort = Literal["rank", "spent", "recent"]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Load the results before the first request; start even without any yet."""
    store.refresh_if_needed()
    yield
    store.forget()


app = FastAPI(title="Market Basket Analysis API", version="2.0.0", lifespan=lifespan)


@app.exception_handler(psycopg.OperationalError)
def database_down(request: Request, error: psycopg.OperationalError) -> JSONResponse:
    """503 without any detail of the connection."""
    return JSONResponse({"detail": "The results database is not reachable."}, 503)


def csv_file(text: str, name: str) -> Response:
    """CSV text as a file to download."""
    return Response(
        text,
        media_type="text/csv",
        headers={"content-disposition": f'attachment; filename="{name}"'},
    )


def to_models[M: BaseModel](df: pd.DataFrame, schema: type[M]) -> list[M]:
    """Rows of df as schema objects (M = any Pydantic schema), extra columns dropped."""
    rows = df[list(schema.model_fields)].to_dict(orient="records")
    return [schema(**row) for row in rows]


@app.get("/health")
def health() -> Health:
    """Liveness check, with the size and the date of the results."""
    data = store.loaded_data()
    if data is None:
        return Health(status="empty", as_of=None, rules=0, products=0, customers=0)
    return Health(
        status="ok",
        as_of=data["as_of"],
        rules=len(data["rules"]),
        products=len(data["products"]),
        customers=len(data["customers"]),
    )


@app.get("/runs")
def get_runs() -> list[Run]:
    """Last pipeline runs, newest first, failures included."""
    return [Run(**run) for run in store.last_runs()]


@app.get("/rules")
def get_rules(
    data: Data,
    min_confidence: MinConfidence = 0.0,
    min_lift: MinLift = 0.0,
    product: ProductText = None,
    sort: RuleSort = "lift",
    other_range: bool = False,
    limit: Annotated[int, Query(ge=1, le=RULES_MAX_LIMIT)] = 50,
) -> RulesPage:
    """Association rules filtered by thresholds and product (code or name)."""
    total, rules = products.filter_rules(
        data["rules"], min_confidence, min_lift, product, sort, limit, other_range
    )
    return RulesPage(total=total, rules=to_models(rules, Rule))


@app.get("/rules/export", response_class=Response)
def export_rules(
    data: Data,
    min_confidence: MinConfidence = 0.0,
    min_lift: MinLift = 0.0,
    product: ProductText = None,
    sort: RuleSort = "lift",
    other_range: bool = False,
) -> Response:
    """Every rule matching the filters, as a CSV file (no limit)."""
    all_rules = data["rules"]
    _, rules = products.filter_rules(
        all_rules, min_confidence, min_lift, product, sort, len(all_rules), other_range
    )
    return csv_file(products.rules_csv(rules), "rules.csv")


@app.get("/products")
def get_products(
    data: Data,
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 20,
) -> list[Product]:
    """Product search; an empty query returns the most bought products."""
    return to_models(products.search_products(data["products"], q, limit), Product)


@app.post("/recommend")
def post_recommend(data: Data, basket: BasketIn) -> Recommendations:
    """Products to suggest for a basket, from the rules it fully contains."""
    best, unknown = products.recommend(
        data["rules"], data["names"], basket.items, basket.k
    )
    best = best.rename(
        columns={
            "consequent": "stock_code",
            "consequent_name": "description",
            "antecedent": "because",
        }
    )
    return Recommendations(
        recommendations=to_models(best, Recommendation), unknown_codes=unknown
    )


@app.get("/scenarios")
def get_scenarios(data: Data) -> list[Scenario]:
    """Example baskets built from the rules (2+ products, no product shared)."""
    return to_models(data["scenarios"], Scenario)


def rows_of(df: pd.DataFrame, segment: int) -> pd.DataFrame:
    """Rows of one segment in a table with a segment column."""
    return df[df["segment"] == segment]


@app.get("/segments")
def get_segments(data: Data) -> list[SegmentProfile]:
    """Profile of each segment: shares, RFM, radar scores, top products."""
    return [
        SegmentProfile(
            **row,  # extra columns are ignored by Pydantic
            top_products=to_models(
                rows_of(data["top_products"], row["segment"]), SegmentProduct
            ),
            revenue_by_band=to_models(
                rows_of(data["band_revenue"], row["segment"]), BandRevenue
            ),
        )
        for row in data["profiles"].to_dict(orient="records")
    ]


@app.get("/segments/map")
def get_segment_map(
    data: Data,
    n: Annotated[int, Query(ge=1, le=MAP_MAX_POINTS)] = 1_500,
) -> list[MapPoint]:
    """About n customers (R, F, M, segment), sampled per segment; no customer id."""
    return to_models(segments.sample_customers(data["customers"], n), MapPoint)


@app.get("/segments/grid")
def get_segment_grid(data: Data) -> list[GridCell]:
    """Customers per recency quintile x frequency band (25 cells)."""
    return to_models(data["grid"], GridCell)


@app.get("/segments/k")
def get_segment_k(data: Data) -> KReport:
    """Silhouette of each number of segments tried, and the number kept."""
    return KReport(**data["k_report"])


@app.get("/segments/transitions")
def get_segment_transitions(data: Data) -> Transitions:
    """Customers moving between segments in the last 90 days (same model)."""
    flows = data["transitions"]
    return Transitions(
        date_before=str(flows["date_before"].iloc[0]),
        date_now=str(flows["date_now"].iloc[0]),
        flows=to_models(flows, Flow),
    )


@app.get("/timeline")
def get_timeline(data: Data) -> list[Month]:
    """Revenue, invoices and customers per month; partial months flagged."""
    return to_models(data["timeline"], Month)


@app.get("/model")
def get_model(data: Data) -> ModelReport:
    """Repurchase model on its test period: metrics, curves, calibration."""
    return ModelReport(metrics=data["stats"]["model"], **data["model"])


@app.get("/stats")
def get_stats(data: Data) -> Stats:
    """Key figures of the data, the rules and the repurchase model."""
    return Stats(**data["stats"])


@app.get("/calls")
def get_calls(
    data: Data,
    latest: LatestActions,
    list_name: ListName = "call",
    segment: Segment = None,
    this_week: bool = False,
    sort: CallSort = "rank",
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 100,
) -> CallPage:
    """One call list, sorted, without the customers already treated."""
    totals, customers = calls.call_page(
        data["customers"], latest, data["as_of"], list_name, segment, this_week, sort
    )
    rows = listed_customers(customers.head(limit), data)
    return CallPage(**totals, customers=rows)


@app.get("/calls/export", response_class=Response)
def export_calls(
    data: Data,
    latest: LatestActions,
    list_name: ListName = "call",
    segment: Segment = None,
    this_week: bool = False,
    sort: CallSort = "rank",
) -> Response:
    """The same list as a CSV file, without limit."""
    _, customers = calls.call_page(
        data["customers"], latest, data["as_of"], list_name, segment, this_week, sort
    )
    reasons = [list_reason(row) for row in customers.itertuples()]
    return csv_file(calls.calls_csv(customers.assign(reason=reasons)), "calls.csv")


@app.get("/follow-up")
def get_follow_up(
    data: Data, actions: Annotated[pd.DataFrame, Depends(store.all_actions)]
) -> FollowUp:
    """Orders after the calls, against listed customers nobody called."""
    return FollowUp(
        **follow_up(actions, data["call_history"], data["orders"], data["as_of"])
    )


@app.get("/at-risk")
def get_at_risk(
    customers: Contactable,
    threshold: Threshold = 0.3,
    top: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 50,
    segment: Segment = None,
    sort: AtRiskSort = "spend",
    group: CallGroup | None = None,
) -> AtRiskPage:
    """Customers unlikely to buy within 90 days, by net spend or money at stake."""
    totals, rows = calls.at_risk(customers, threshold, top, segment, sort, group)
    return AtRiskPage(**totals, customers=to_models(rows, AtRiskCustomer))


@app.get("/at-risk/export", response_class=Response)
def export_at_risk(
    customers: Contactable,
    threshold: Threshold = 0.3,
    segment: Segment = None,
    sort: AtRiskSort = "spend",
    group: CallGroup | None = None,
    top: Annotated[int | None, Query(ge=1)] = None,
) -> Response:
    """Customers matching the filters as a CSV file: all, or the first top (this week)."""
    limit = top or len(customers)
    _, rows = calls.at_risk(customers, threshold, limit, segment, sort, group)
    return csv_file(calls.at_risk_csv(rows), "win-back.csv")


@app.get("/at-risk/histogram")
def get_at_risk_histogram(
    customers: Contactable, segment: Segment = None
) -> list[HistogramBin]:
    """Customers and net spend per repurchase probability bin (width 0.05)."""
    return to_models(calls.proba_histogram(customers, segment), HistogramBin)


@app.get("/customers/{customer_id}")
def get_customer(data: Data, latest: LatestActions, customer_id: int) -> CustomerCard:
    """Customer card: why now (rhythm, risk), what they buy, what to offer."""
    card = customer_card(data, latest, customer_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Unknown customer number.")
    return CustomerCard(**card)


@app.post("/customers/{customer_id}/status")
def post_status(data: Data, customer_id: int, body: StatusIn) -> CustomerStatus:
    """Record what the merchant did; to_call undoes it."""
    if customer_id not in data["customers"]["customer_id"].values:
        raise HTTPException(status_code=404, detail="Unknown customer number.")
    store.add_action(customer_id, body.status, data["as_of"])
    return CustomerStatus(status=body.status, as_of=data["as_of"])
