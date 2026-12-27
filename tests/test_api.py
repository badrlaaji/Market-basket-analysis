"""Tests for the FastAPI app, on a real PostgreSQL filled with tiny results.

No Spark here: this file must also run in the API image (no pyspark).
"""

from collections.abc import Iterator
from datetime import date, timedelta

import pandas as pd
import psycopg
import pytest
from fastapi.testclient import TestClient

from api import calls, csv_export, store
from api.main import app
from pipeline.load import load_results
from tests.database import empty_results_database
from tests.sample import AS_OF, K_REPORT, STATS, sample_results


@pytest.fixture
def url(monkeypatch: pytest.MonkeyPatch) -> str:
    """An empty results database, known by the API."""
    url = empty_results_database()
    monkeypatch.setenv("RESULTS_URL", url)
    return url


@pytest.fixture
def client(url: str) -> Iterator[TestClient]:
    """App started on tiny results; the with block runs the lifespan."""
    load_results(sample_results(), url)
    with TestClient(app) as test_client:
        yield test_client


def set_status(client: TestClient, customer_id: int, status: str) -> dict:
    """Record what the merchant did with one customer."""
    response = client.post(f"/customers/{customer_id}/status", json={"status": status})
    assert response.status_code == 200
    return response.json()


def ids(client: TestClient, path: str) -> list[int]:
    """Customer numbers of a list."""
    return [c["customer_id"] for c in client.get(path).json()["customers"]]


def codes(rules: list[dict]) -> list[tuple[list[str], str]]:
    """(antecedent, consequent) of each rule, in response order."""
    return [(rule["antecedent"], rule["consequent"]) for rule in rules]


def test_health(client: TestClient) -> None:
    """The results of the last run are loaded."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "as_of": AS_OF,
        "rules": 5,
        "products": 5,
        "customers": 6,
    }


def test_rules_thresholds_sort_and_limit(client: TestClient) -> None:
    """confidence >= 0.3 and lift >= 2 keep 4 rules; sorted by lift; limit 2."""
    body = client.get("/rules?min_confidence=0.3&min_lift=2&limit=2").json()
    assert body["total"] == 4
    assert codes(body["rules"]) == [(["A", "D"], "C"), (["A"], "B")]
    body = client.get("/rules?min_confidence=0.3&min_lift=2&sort=confidence").json()
    assert [rule["confidence"] for rule in body["rules"]] == [0.8, 0.6, 0.5, 0.3]


def test_rules_product_search_by_name(client: TestClient) -> None:
    """'lamp' matches the 3 rules with BLUE LAMP; names are added."""
    body = client.get("/rules?product=Lamp").json()
    assert body["total"] == 3
    assert codes(body["rules"]) == [(["A"], "B"), (["B"], "A"), (["D"], "B")]
    assert body["rules"][0]["consequent_name"] == "BLUE LAMP"
    assert body["rules"][1]["antecedent_names"] == ["BLUE LAMP"]


@pytest.mark.parametrize(
    "query",
    ["min_confidence=1.5", "min_lift=-1", "limit=0", "limit=2001", "sort=price"],
)
def test_rules_rejects_bad_parameters(client: TestClient, query: str) -> None:
    """Out-of-range or unknown values are rejected with 422."""
    assert client.get(f"/rules?{query}").status_code == 422


def test_rules_limit_up_to_2000(client: TestClient) -> None:
    """The /rules chart loads every rule: limit accepts up to 2,000."""
    body = client.get("/rules?limit=2000").json()
    assert (body["total"], len(body["rules"])) == (5, 5)


def test_rules_export_csv(client: TestClient) -> None:
    """Same filters as /rules, no limit; antecedents joined with " + "."""
    response = client.get("/rules/export?min_lift=2")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    lines = response.text.splitlines()
    assert lines[0] == (
        "antecedent,antecedent_names,consequent,consequent_name,support,confidence,lift"
    )
    assert len(lines) == 1 + 4  # header + the 4 rules with lift >= 2
    assert lines[1] == "A + D,RED MUG + PINK BAG,C,GREEN BOX,0.05,0.5,4.0"


def test_rules_export_rejects_bad_parameters(client: TestClient) -> None:
    """The export validates its filters like /rules."""
    assert client.get("/rules/export?min_confidence=2").status_code == 422


def test_products_search(client: TestClient) -> None:
    """Search by name or code prefix; an empty query lists popular products."""
    assert [p["stock_code"] for p in client.get("/products?q=tea").json()] == ["E"]
    popular = client.get("/products?limit=2").json()
    assert popular == [
        {
            "stock_code": "A",
            "description": "RED MUG",
            "n_invoices": 50,
            "in_rules": True,
        },
        {
            "stock_code": "B",
            "description": "BLUE LAMP",
            "n_invoices": 40,
            "in_rules": True,
        },
    ]


def test_recommend_dedup_by_best_lift(client: TestClient) -> None:
    """Basket {A, D}: C comes from 2 rules, kept once with lift 4.0."""
    body = client.post("/recommend", json={"items": ["a", " D ", "ZZZ"]}).json()
    assert [
        (r["stock_code"], r["lift"], r["because"]) for r in body["recommendations"]
    ] == [
        ("C", 4.0, ["A", "D"]),
        ("B", 3.0, ["A"]),
    ]
    # base rate = confidence / lift: 0.5 / 4.0 and 0.6 / 3.0
    assert [r["base_rate"] for r in body["recommendations"]] == pytest.approx(
        [0.125, 0.2]
    )
    assert body["recommendations"][0]["description"] == "GREEN BOX"
    assert body["unknown_codes"] == ["ZZZ"]


def test_recommend_skips_basket_items_and_applies_k(client: TestClient) -> None:
    """Basket {A, B}: B and A are already in it, so only C is suggested."""
    body = client.post("/recommend", json={"items": ["A", "B"], "k": 5}).json()
    assert [r["stock_code"] for r in body["recommendations"]] == ["C"]
    body = client.post("/recommend", json={"items": ["A", "D"], "k": 1}).json()
    assert [r["stock_code"] for r in body["recommendations"]] == ["C"]


def test_recommend_basket_without_rule(client: TestClient) -> None:
    """A product without any rule gives an empty list, not an error."""
    body = client.post("/recommend", json={"items": ["E"]}).json()
    assert body == {"recommendations": [], "unknown_codes": []}


@pytest.mark.parametrize(
    "payload", [{"items": ["A"] * 51}, {"items": ["A"], "k": 0}, {"k": 3}]
)
def test_recommend_rejects_bad_body(client: TestClient, payload: dict) -> None:
    """Too many items, k out of range or no items: 422."""
    assert client.post("/recommend", json=payload).status_code == 422


def test_segments(client: TestClient) -> None:
    """Profiles with shares, median R, F, M and the segment's top products."""
    body = client.get("/segments").json()
    assert [s["segment_name"] for s in body] == ["Champions", "Lost"]
    assert (body[0]["customer_share"], body[0]["revenue_share"]) == (0.5, 0.5636)
    assert (body[0]["recency_median"], body[1]["monetary_median"]) == (10.0, 300.0)
    assert [p["stock_code"] for p in body[0]["top_products"]] == ["B", "A"]
    assert [p["stock_code"] for p in body[1]["top_products"]] == ["E"]


def test_segments_radar_scores(client: TestClient) -> None:
    """Mean percentile rank x 100; recent customers score high on recency."""
    champions, lost = client.get("/segments").json()
    # -recency ranks: 101 (5 days) 6/6, 105 5/6, 106 4/6 | 102 3/6, 103 2/6, 104 1/6
    assert champions["score_recency"] == pytest.approx(500 / 6)
    assert lost["score_recency"] == pytest.approx(200 / 6)
    for key in ["score_frequency", "score_monetary", "score_basket"]:
        assert 0 <= lost[key] <= 100
    assert champions["score_repurchase"] > lost["score_repurchase"]


def test_segments_revenue_by_band(client: TestClient) -> None:
    """Revenue per frequency band: 105 (8) and 106 (6) both in 5-9."""
    champions, lost = client.get("/segments").json()
    assert {
        b["frequency_band"]: b["revenue"] for b in champions["revenue_by_band"]
    } == {
        "5-9": 1050.0,
        "10+": 500.0,
    }
    assert {b["frequency_band"]: b["n_customers"] for b in lost["revenue_by_band"]} == {
        "1": 2,
        "2": 1,
    }


def test_segments_map(client: TestClient) -> None:
    """Sample keeps each segment's share; no customer id; same sample twice."""
    points = client.get("/segments/map?n=3").json()
    assert set(points[0]) == {"recency", "frequency", "monetary", "segment"}
    assert sorted(p["segment"] for p in points) == [0, 0, 1, 1]  # half of 3 + 3
    assert client.get("/segments/map?n=3").json() == points
    assert len(client.get("/segments/map").json()) == 6  # default n > customers


@pytest.mark.parametrize("query", ["n=0", "n=6001"])
def test_segments_map_rejects_bad_n(client: TestClient, query: str) -> None:
    """n outside [1, 6000]: 422."""
    assert client.get(f"/segments/map?{query}").status_code == 422


def test_segments_grid(client: TestClient) -> None:
    """5 recency quintiles x 5 fixed frequency bands, every customer counted once."""
    cells = client.get("/segments/grid").json()
    assert len(cells) == 25
    assert sum(c["n_customers"] for c in cells) == 6
    by_cell = {(c["recency_quintile"], c["frequency_band"]): c for c in cells}
    # Recency 5 and 10 days: first quintile; frequency 10 -> "10+", 8 -> "5-9"
    assert by_cell[(1, "10+")]["n_customers"] == 1
    assert by_cell[(1, "5-9")]["top_segment"] == 0
    assert (by_cell[(1, "1")]["n_customers"], by_cell[(1, "1")]["top_segment"]) == (
        0,
        None,
    )
    assert (by_cell[(1, "1")]["recency_min"], by_cell[(1, "1")]["recency_max"]) == (
        5,
        10,
    )
    assert by_cell[(5, "1")]["top_segment"] == 1  # customer 104: 500 days, 1 invoice


def test_segments_k(client: TestClient) -> None:
    """The k report is returned as written by the pipeline."""
    assert client.get("/segments/k").json() == K_REPORT


def test_segments_transitions(client: TestClient) -> None:
    """Dates once, then one flow per (before, now) pair; -1 = new customers."""
    body = client.get("/segments/transitions").json()
    assert (body["date_before"], body["date_now"]) == ("2011-09-11", "2011-12-10")
    assert body["flows"][0] == {
        "segment_before": -1,
        "segment_now": 1,
        "n_customers": 2,
    }
    assert sum(flow["n_customers"] for flow in body["flows"]) == 6


def test_scenarios(client: TestClient) -> None:
    """Only antecedents of 2+ products: {A, D}, with its product names."""
    assert client.get("/scenarios").json() == [
        {"items": ["A", "D"], "names": ["RED MUG", "PINK BAG"], "n_rules": 1}
    ]


def test_timeline(client: TestClient) -> None:
    """Monthly sales as written by the pipeline, partial month flagged."""
    body = client.get("/timeline").json()
    assert [m["month"] for m in body] == ["2011-11", "2011-12"]
    assert [m["complete"] for m in body] == [True, False]


def test_model(client: TestClient) -> None:
    """Metrics from stats.json, curves and calibration from model_report.json."""
    body = client.get("/model").json()
    assert body["metrics"] == STATS["model"]
    assert body["pr"]["model"][0] == {"x": 0.0, "y": 1.0}
    assert body["calibration"][0]["n"] == 4
    assert [i["feature"] for i in body["importances"]] == ["frequency", "recency"]


def test_stats(client: TestClient) -> None:
    """stats.json is returned as written by the pipeline."""
    assert client.get("/stats").json() == STATS


def test_at_risk_threshold_sort_and_top(client: TestClient) -> None:
    """4 customers below 0.3; highest net value first; integer ids; top 2."""
    body = client.get("/at-risk?threshold=0.3&top=2").json()
    assert body["total"] == 4
    assert body["revenue_at_risk"] == 450.0  # net: 300 + 0 + 100 + 50, all 4 counted
    assert body["orders"] == 10  # invoices of all 4: 1 + 2 + 1 + 6, before the limit
    assert [c["customer_id"] for c in body["customers"]] == [102, 104]
    assert all(isinstance(c["customer_id"], int) for c in body["customers"])
    assert body["customers"][0]["segment_name"] == "Lost"


def test_at_risk_customer_who_cancelled_everything_comes_last(
    client: TestClient,
) -> None:
    """103 has the highest gross value (800) but a net value of 0: last."""
    body = client.get("/at-risk?threshold=0.3").json()
    assert [c["customer_id"] for c in body["customers"]] == [102, 104, 106, 103]
    last = body["customers"][-1]
    assert (last["monetary"], last["monetary_net"]) == (800.0, 0.0)


def test_at_risk_one_segment(client: TestClient) -> None:
    """segment=0: only customer 106 (0.25) is below 0.3."""
    body = client.get("/at-risk?threshold=0.3&segment=0").json()
    assert (body["total"], body["revenue_at_risk"]) == (1, 50.0)
    assert [c["customer_id"] for c in body["customers"]] == [106]
    assert client.get("/at-risk?segment=7").json()["total"] == 0  # unknown segment


def test_at_risk_histogram(client: TestClient) -> None:
    """20 bins of width 0.05; every customer in one bin; net spend summed."""
    bins = client.get("/at-risk/histogram").json()
    assert len(bins) == 20
    assert sum(b["n_customers"] for b in bins) == 6
    assert bins[1] == {
        "start": 0.05,
        "end": 0.1,
        "n_customers": 1,
        "monetary_net": 100.0,
    }
    lost = client.get("/at-risk/histogram?segment=1").json()
    assert [b["n_customers"] for b in lost if b["n_customers"]] == [1, 1, 1]


@pytest.mark.parametrize(
    "query",
    ["threshold=1.5", "threshold=-0.1", "top=0", "segment=-1", "sort=price"],
)
def test_at_risk_rejects_bad_parameters(client: TestClient, query: str) -> None:
    """Threshold outside [0, 1], top < 1 or an unknown sort: 422."""
    assert client.get(f"/at-risk?{query}").status_code == 422


def test_at_risk_returns_recency_and_stake(client: TestClient) -> None:
    """recency comes from the segments; stake = 12-month spend x (1 - chance)."""
    body = client.get("/at-risk?threshold=0.3").json()
    first = body["customers"][0]
    assert first["customer_id"] == 102
    assert first["recency"] == 300
    assert first["stake"] == pytest.approx(300.0 * (1 - 0.2))


def test_at_risk_sort_by_stake(client: TestClient) -> None:
    """101 spent more than 102 but will likely come back (0.9): less at stake.

    103 and 104 bought nothing in the last 12 months: nothing left at stake,
    so the one who spent more (104: 100 against 0) comes first.
    """
    body = client.get("/at-risk?threshold=1&sort=stake").json()
    # stakes: 102 240, 105 160, 101 50, 106 37.5, 104 0, 103 0
    assert [c["customer_id"] for c in body["customers"]] == [
        102,
        105,
        101,
        106,
        104,
        103,
    ]
    assert [c["stake"] for c in body["customers"]] == pytest.approx(
        [240.0, 160.0, 50.0, 37.5, 0.0, 0.0]
    )
    assert body["customers"][0]["spend_12m"] == 300.0


def test_at_risk_default_sort_is_unchanged(client: TestClient) -> None:
    """Without sort, or with sort=spend: highest net spend first, as before."""
    default = client.get("/at-risk?threshold=1").json()
    spend = client.get("/at-risk?threshold=1&sort=spend").json()
    expected = [105, 101, 102, 104, 106, 103]
    assert [c["customer_id"] for c in default["customers"]] == expected
    assert [c["customer_id"] for c in spend["customers"]] == expected


def test_at_risk_export_csv(client: TestClient) -> None:
    """Same filters and sort as /at-risk, no limit; one row per customer."""
    response = client.get("/at-risk/export?threshold=1&sort=stake")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    lines = response.text.splitlines()
    assert lines[0] == (
        "customer_id,list,group,chance_90d,last_order_days_ago,money_at_stake,"
        "spent_12_months,spent_net,spent_gross"
    )
    assert len(lines) == 1 + 6  # header + every customer below 1
    assert lines[1] == "102,one_order,Lost,0.2,300,240.0,300.0,300.0,300.0"
    assert [line.split(",")[0] for line in lines[1:]] == [
        "102",
        "105",
        "101",
        "106",
        "104",
        "103",
    ]


def test_at_risk_export_one_segment(client: TestClient) -> None:
    """segment=0 and threshold 0.3: only customer 106."""
    lines = client.get("/at-risk/export?threshold=0.3&segment=0").text.splitlines()
    assert [line.split(",")[0] for line in lines[1:]] == ["106"]


@pytest.mark.parametrize("query", ["threshold=2", "sort=price", "segment=-1"])
def test_at_risk_export_rejects_bad_parameters(client: TestClient, query: str) -> None:
    """The export validates its filters like /at-risk."""
    assert client.get(f"/at-risk/export?{query}").status_code == 422


def test_csv_cells_cannot_start_a_formula() -> None:
    """Text starting with =, +, -, @ gets a quote; numbers stay numbers."""
    table = pd.DataFrame(
        {
            "name": ["=SUM(A1)", "+33", "-cmd", "@me", "Mug", "\tx"],
            "value": [-25.5, 1.0, 2.0, 3.0, 4.0, 5.0],
        }
    )
    safe = csv_export.neutralize_formulas(table)
    assert list(safe["name"]) == ["'=SUM(A1)", "'+33", "'-cmd", "'@me", "Mug", "'\tx"]
    assert list(safe["value"]) == [-25.5, 1.0, 2.0, 3.0, 4.0, 5.0]
    assert table.loc[0, "name"] == "=SUM(A1)"  # the input is not changed


def test_customer_card_regular_customer(client: TestClient) -> None:
    """105: ordered 10 days ago, usually every 20 days: not overdue; low risk."""
    card = client.get("/customers/105").json()
    assert (card["segment_name"], card["country"], card["recency"]) == (
        "Champions",
        "Germany",
        10,
    )
    assert (card["usual_gap_days"], card["overdue"], card["rough_rhythm"]) == (
        20.0,
        False,
        False,
    )
    assert card["risk_level"] == "low"  # 60 % chance of ordering within 90 days
    assert card["stake"] == pytest.approx(160.0)  # 400 in 12 months x (1 - 0.6)
    assert (card["spend_12m"], card["spend_prev_12m"]) == (400.0, 600.0)
    # An order is an order day, as in "One order day" and the reasons
    assert card["n_orders"] == 6
    assert card["average_order"] == pytest.approx(900.0 / 6)


def test_customer_card_products_lost_and_offers(client: TestClient) -> None:
    """Top 3 still bought, due ones first (E, lost, is listed apart); offers new."""
    card = client.get("/customers/105").json()
    assert [p["stock_code"] for p in card["products"]] == ["D", "A", "B"]
    assert card["products"][0] == {
        "stock_code": "D",
        "description": "PINK BAG",
        "n_orders": 3,
        "usual_gap_days": 30.0,
        "days_since": 60,
        "due": True,
    }
    assert [p["due"] for p in card["products"]] == [True, False, False]
    assert card["lost_products"] == [
        {
            "stock_code": "E",
            "description": "TEA SET",
            "n_orders": 4,
            "usual_gap_days": 30.0,
            "days_since": 90,
        }
    ]
    # basket {A, D, E, B}: C (A + D, lift 4) only; B is his own product
    offers = card["offers"]
    assert [(o["stock_code"], o["kind"]) for o in offers][:1] == [("C", "pattern")]
    assert offers[0]["because"] == ["RED MUG", "PINK BAG"]
    assert offers[0]["lift"] == 4.0
    assert all(o["stock_code"] not in {"A", "B", "D", "E"} for o in offers)


def test_customer_card_without_rhythm_gets_best_sellers(client: TestClient) -> None:
    """102 ordered on one day only: no rhythm; no rule from E: best sellers, labelled."""
    card = client.get("/customers/102").json()
    assert (card["usual_gap_days"], card["overdue"]) == (None, None)
    assert card["risk_level"] == "high"  # 20 %: said as it is, not against the others
    assert [(o["stock_code"], o["kind"]) for o in card["offers"]] == [
        ("A", "best_seller"),
        ("B", "best_seller"),
    ]
    assert card["offers"][0]["because"] == []
    assert card["lost_products"] == []


def test_customer_card_overdue_and_rough_rhythm(client: TestClient) -> None:
    """103: 400 days since the last order, usually 100: overdue (> 1.5 x 100).

    Only 2 order days: the rhythm is rough. 104 is the lowest score: high risk.
    """
    card = client.get("/customers/103").json()
    assert (card["overdue"], card["rough_rhythm"]) == (True, True)
    assert client.get("/customers/104").json()["risk_level"] == "high"


@pytest.mark.parametrize(("path", "status"), [("999", 404), ("abc", 422)])
def test_customer_card_unknown_customer(
    client: TestClient, path: str, status: int
) -> None:
    """An unknown number: 404; not a number: 422."""
    assert client.get(f"/customers/{path}").status_code == status


def test_at_risk_groups(client: TestClient) -> None:
    """Call now: 2+ orders within a year; lost: over a year; one order apart."""
    body = client.get("/at-risk?threshold=1").json()
    assert body["groups"] == {"now": 3, "lost": 1, "one_order": 2}
    by_group = {
        group: [
            c["customer_id"]
            for c in client.get(f"/at-risk?threshold=1&group={group}").json()[
                "customers"
            ]
        ]
        for group in ["now", "lost", "one_order"]
    }
    assert by_group == {"now": [105, 101, 106], "lost": [103], "one_order": [102, 104]}
    now = client.get("/at-risk?threshold=1&group=now").json()
    assert (now["total"], now["groups"]["lost"]) == (3, 1)  # counts stay for the tabs
    assert client.get("/at-risk?group=gone").status_code == 422


def test_at_risk_export_one_group(client: TestClient) -> None:
    """The CSV follows the list on screen."""
    lines = client.get("/at-risk/export?threshold=1&group=lost").text.splitlines()
    assert [line.split(",")[0] for line in lines[1:]] == ["103"]


def test_customer_card_reasons(client: TestClient) -> None:
    """Two or three plain sentences say why the customer is on the list."""
    assert client.get("/customers/102").json()["reasons"] == ["Ordered only once."]
    assert client.get("/customers/103").json()["reasons"] == [
        "Last order 400 days ago; usually orders every 100 days.",
        "Nothing bought in the last 12 months (£800 the 12 months before).",
    ]
    assert client.get("/customers/105").json()["reasons"] == [
        "Spent 33% less in the last 12 months than the 12 months before.",
        "1 usual product is due for reorder.",
    ]
    assert client.get("/customers/106").json()["reasons"] == [
        "Last order 20 days ago; usually orders every 15 days.",
        "Most orders fall in October to December: a quiet summer can be normal.",
    ]


def test_call_group_counts_order_days_not_invoices() -> None:
    """Two invoices on the same day are one visit: "one order only", not "call now"."""
    recency = pd.Series([10, 183, 400, 400])
    order_days = pd.Series([2, 1, 3, 1])
    assert calls.call_group(recency, order_days).tolist() == [
        "now",
        "one_order",
        "lost",
        "one_order",
    ]


def risk_table(**columns: list) -> pd.DataFrame:
    """Customers as the store loads them, 3 lost ones by default."""
    table = {
        "customer_id": [1, 2, 3],
        "proba_90d": [0.1, 0.1, 0.1],
        "monetary_net": [10.0, 300.0, 50.0],
        "frequency": [1, 1, 1],
        "recency": [400, 400, 400],
        "stake": [0.0, 0.0, 0.0],
        "call_group": ["lost", "lost", "lost"],
    }
    return pd.DataFrame(table | columns)


def test_stake_ties_sorted_by_spend() -> None:
    """Lost customers all have 0 at stake: the biggest past spenders first."""
    _, rows = calls.at_risk(risk_table(), 0.3, 10, sort="stake", group="lost")
    assert rows["customer_id"].tolist() == [2, 3, 1]


def test_new_customers_left_out_of_the_lists() -> None:
    """A first order 3 days ago is not a lost habit: in no list, in no count."""
    scores = risk_table(
        recency=[3, 200, 3],
        stake=[5.0, 6.0, 7.0],
        call_group=["one_order", "one_order", "now"],
    )
    totals, rows = calls.at_risk(scores, 0.3, 10, sort="stake")
    assert rows["customer_id"].tolist() == [3, 2]
    assert totals["groups"] == {"now": 1, "lost": 0, "one_order": 1}
    assert totals["total"] == 2


def test_at_risk_export_this_weeks_calls(client: TestClient) -> None:
    """top keeps the first rows only: the calls of this week."""
    lines = client.get("/at-risk/export?threshold=1&sort=stake&top=2").text.splitlines()
    assert [line.split(",")[0] for line in lines[1:]] == ["102", "105"]
    assert client.get("/at-risk/export?top=0").status_code == 422


# --- Call lists and customer statuses


def many_calls(n: int) -> dict:
    """Results with n customers to call (201, 202...), biggest stake first."""
    results = sample_results()
    customers = results["tables"]["customers"]
    model = customers[customers["call_list"] == "call"].iloc[[0]]
    rows = pd.concat([model] * n, ignore_index=True).assign(
        customer_id=range(201, 201 + n),
        call_rank=range(1, n + 1),
        stake=[1000.0 - i for i in range(n)],
    )
    others = customers[customers["call_list"] != "call"]
    results["tables"]["customers"] = pd.concat([others, rows], ignore_index=True)
    return results


def test_calls_list_says_who_and_why(client: TestClient) -> None:
    """106 orders every 15 days, silent for 20, 25 % chance: the only call."""
    body = client.get("/calls").json()
    assert (body["as_of"], body["total"]) == (AS_OF, 1)
    assert body["counts"] == {"call": 1, "lost": 1, "one_order": 2}
    customer = body["customers"][0]
    assert (customer["customer_id"], customer["country"]) == (106, "Spain")
    assert customer["orders"] == [{"day": "2011-11-20", "amount": 50.0}]
    assert customer["missed_orders"] == 1  # one expected on day 15, silent for 20
    assert "usually orders every 15 days" in customer["reason"]


def test_calls_other_lists_and_bad_name(client: TestClient) -> None:
    assert ids(client, "/calls?list=lost") == [103]
    assert ids(client, "/calls?list=one_order") == [102, 104]
    assert client.get("/calls?list=vip").status_code == 422


def test_calls_say_what_to_ask_about(client: TestClient) -> None:
    """The first product of the card: the one to talk about on the phone."""
    for path in ["/calls", "/calls?list=lost", "/calls?list=one_order"]:
        for customer in client.get(path).json()["customers"]:
            card = client.get(f"/customers/{customer['customer_id']}").json()
            first = card["products"][0]["description"] if card["products"] else None
            assert customer["ask_about"] == first
            assert customer["segment"] == card["segment"]


def test_calls_sorted_by_another_column(url: str) -> None:
    """The week stays the 25 most at stake; the sort only changes their order."""
    results = many_calls(30)
    customers = results["tables"]["customers"]
    listed = customers["call_list"] == "call"
    customers.loc[listed, "recency"] = [100 - i for i in range(30)]
    customers.loc[listed, "monetary_net"] = [float(i) for i in range(30)]
    load_results(results, url)
    with TestClient(app) as client:
        assert ids(client, "/calls?this_week=true")[:2] == [201, 202]
        assert ids(client, "/calls?this_week=true&sort=spent")[:2] == [225, 224]
        assert ids(client, "/calls?this_week=true&sort=recent")[:2] == [225, 224]
        assert ids(client, "/calls?sort=spent")[0] == 230
        lines = client.get("/calls/export?sort=spent").text.splitlines()
        assert lines[1].startswith("230,")
        assert client.get("/calls?sort=name").status_code == 422


def test_this_week_is_25_calls_and_shrinks(url: str) -> None:
    """A treated customer leaves the week; nobody takes the free place."""
    load_results(many_calls(30), url)
    with TestClient(app) as client:
        body = client.get("/calls?this_week=true").json()
        assert body["week"] == {"target": 25, "done": 0, "left": 25}
        assert len(body["customers"]) == 25
        set_status(client, 201, "called")
        set_status(client, 202, "no_answer")
        body = client.get("/calls?this_week=true").json()
        assert body["week"] == {"target": 25, "done": 2, "left": 23}
        assert [c["customer_id"] for c in body["customers"]] == list(range(203, 226))
        assert body["handled"] == [
            {"customer_id": 201, "status": "called", "as_of": AS_OF},
            {"customer_id": 202, "status": "no_answer", "as_of": AS_OF},
        ]


def test_undo_puts_the_customer_back(client: TestClient) -> None:
    set_status(client, 106, "called")
    assert ids(client, "/calls") == []
    set_status(client, 106, "to_call")
    assert ids(client, "/calls") == [106]
    assert client.get("/calls").json()["week"]["done"] == 0


@pytest.mark.parametrize(
    ("status", "days", "listed"),
    [
        ("called", 29, False),
        ("called", 30, True),
        ("no_answer", 6, False),
        ("no_answer", 7, True),
        ("do_not_contact", 5000, False),
    ],
)
def test_customer_comes_back_after_a_while(
    status: str, days: int, listed: bool
) -> None:
    """Counted on the dates of the data: next Monday, no answer is to call again."""
    latest = pd.DataFrame(
        {"customer_id": [106], "status": [status], "as_of": ["2011-12-10"]}
    )
    today = str(date(2011, 12, 10) + timedelta(days=days))
    assert (106 not in calls.hidden_customers(latest, today)) == listed


@pytest.mark.parametrize("customer_id", [106, 103, 102])
def test_do_not_contact_is_in_no_list_and_no_export(
    client: TestClient, url: str, customer_id: int
) -> None:
    """Blocking rule: every list and every export that names customers."""
    paths = [
        f"/calls{end}?list={name}&this_week={week}"
        for end in ["", "/export"]
        for name in ["call", "lost", "one_order"]
        for week in ["false", "true"]
    ]
    paths += ["/at-risk?threshold=1", "/at-risk/export?threshold=1", "/follow-up"]
    number = str(customer_id)
    assert any(number in client.get(path).text for path in paths)  # listed before
    set_status(client, customer_id, "called")
    set_status(client, customer_id, "do_not_contact")
    for path in paths:
        response = client.get(path)
        assert response.status_code == 200
        assert number not in response.text, path
    # The API restarted, and the pipeline ran again: still excluded
    load_results(sample_results(), url)
    store.forget()
    for path in paths:
        assert number not in client.get(path).text, path
    # The card stays open to the merchant, who can change their mind
    card = client.get(f"/customers/{customer_id}").json()
    assert card["status"] == {"status": "do_not_contact", "as_of": AS_OF}


def test_every_customer_list_is_covered_by_the_rule() -> None:
    """A new route must be added here, with or without customer numbers."""
    routes = {route.path for route in app.routes if hasattr(route, "response_model")}
    with_customers = {"/calls", "/calls/export", "/at-risk", "/at-risk/export"}
    with_customers |= {"/follow-up"}
    one_customer = {"/customers/{customer_id}", "/customers/{customer_id}/status"}
    no_customer = {"/health", "/runs", "/rules", "/rules/export", "/products"}
    no_customer |= {"/recommend", "/scenarios", "/segments", "/segments/map"}
    no_customer |= {"/segments/grid", "/segments/k", "/segments/transitions"}
    no_customer |= {"/timeline", "/model", "/stats", "/at-risk/histogram"}
    assert routes == with_customers | one_customer | no_customer


def test_status_rejects_unknown_customer_status_and_notes(client: TestClient) -> None:
    """No free note: any other field is refused."""
    path = "/customers/106/status"
    assert client.post(path, json={"status": "vip"}).status_code == 422
    note = {"status": "called", "note": "call Mr Smith at home"}
    assert client.post(path, json=note).status_code == 422
    unknown = client.post("/customers/999/status", json={"status": "called"})
    assert unknown.status_code == 404


def test_calls_export(client: TestClient) -> None:
    response = client.get("/calls/export?list=one_order")
    lines = response.text.splitlines()
    assert lines[0].startswith("customer_id,country,why,last_order_days_ago")
    assert [line.split(",")[0] for line in lines[1:]] == ["102", "104"]
    assert "attachment" in response.headers["content-disposition"]


# --- Results database: reload, empty, down


def test_new_results_are_served_without_restart(
    client: TestClient, url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new run appears by itself, checked every 30 seconds at most."""
    results = sample_results()
    results["tables"]["products"].loc[0, "description"] = "NEW MUG"
    load_results(results, url)
    assert client.get("/products").json()[0]["description"] == "RED MUG"
    monkeypatch.setattr(store, "RELOAD_SECONDS", 0)
    assert client.get("/products").json()[0]["description"] == "NEW MUG"


def test_no_run_yet_is_a_clear_message(url: str) -> None:
    """The API starts before the first pipeline run, then finds it alone."""
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "empty"
        response = client.get("/calls")
        assert response.status_code == 503
        assert "pipeline" in response.json()["detail"]
        load_results(sample_results(), url)
        assert client.get("/calls").status_code == 200


def test_database_down_keeps_results_but_hides_the_lists(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without the statuses a list could name a "do not contact" customer."""
    monkeypatch.setenv("RESULTS_URL", "postgresql://nobody@127.0.0.1:1/none")
    monkeypatch.setattr(store, "RELOAD_SECONDS", 0)
    assert client.get("/products").status_code == 200
    assert client.get("/calls").status_code == 503
    assert client.get("/at-risk").status_code == 503


def test_runs_show_the_last_failure(client: TestClient, url: str) -> None:
    with psycopg.connect(url) as connection:
        connection.execute(
            "INSERT INTO runs (status, error) VALUES ('failed', 'etl: ValueError: x')"
        )
    runs = client.get("/runs").json()
    assert [run["status"] for run in runs] == ["failed", "ok"]
    assert (runs[0]["error"], runs[1]["as_of"]) == ("etl: ValueError: x", AS_OF)


def test_card_shows_orders_and_status(client: TestClient) -> None:
    card = client.get("/customers/105").json()
    assert card["status"] is None
    assert [order["amount"] for order in card["orders"]] == [600.0, 300.0]
    assert (card["call_list"], card["missed_orders"]) == (None, 0)


def test_rules_of_another_range_only(client: TestClient, url: str) -> None:
    """Two shared words = same range: an obvious pair, hidden on request."""
    results = sample_results()
    names = ["RED MUG TEA", "RED MUG COFFEE", "GREEN BOX", "PINK BAG", "TEA SET"]
    results["tables"]["products"]["description"] = names
    load_results(results, url)
    store.forget()
    everything = client.get("/rules").json()
    other = client.get("/rules?other_range=true").json()
    assert (everything["total"], other["total"]) == (5, 3)
    assert {(tuple(r["antecedent"]), r["consequent"]) for r in other["rules"]} == {
        (("A",), "C"),
        (("A", "D"), "C"),
        (("D",), "B"),
    }
    export = client.get("/rules/export?other_range=true").text.splitlines()
    assert len(export) == 1 + 3
