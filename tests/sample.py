"""Tiny pipeline results shared by the API and database tests: 6 customers, 5 products."""

import copy
from typing import Any

import pandas as pd

from pipeline.calls import build_customers

AS_OF = "2011-12-10"

PRODUCTS = pd.DataFrame(
    {
        "stock_code": ["A", "B", "C", "D", "E"],
        "description": ["RED MUG", "BLUE LAMP", "GREEN BOX", "PINK BAG", "TEA SET"],
        "n_invoices": [50, 40, 30, 20, 10],
        "in_rules": [True, True, True, True, False],
    }
)
RULES = pd.DataFrame(
    {
        "antecedent": [["A"], ["A"], ["A", "D"], ["B"], ["D"]],
        "consequent": ["B", "C", "C", "A", "B"],
        "support": [0.20, 0.10, 0.05, 0.20, 0.08],
        "confidence": [0.60, 0.30, 0.50, 0.80, 0.25],
        "lift": [3.0, 2.0, 4.0, 2.5, 1.6],
    }
)
SEGMENTS = pd.DataFrame(
    {
        "customer_id": [101, 102, 103, 104, 105, 106],
        "recency": [5, 300, 400, 500, 10, 20],
        "frequency": [10, 1, 2, 1, 8, 6],
        "monetary": [500.0, 300.0, 800.0, 100.0, 1000.0, 50.0],
        "segment": [0, 1, 1, 1, 0, 0],
    }
)
PROFILES = pd.DataFrame(
    {
        "segment": [0, 1],
        "segment_name": ["Champions", "Lost"],
        "n_customers": [3, 3],
        "customer_share": [0.5, 0.5],
        "revenue_share": [0.5636, 0.4364],  # 1,550 and 1,200 of 2,750
        "recency_mean": [11.67, 400.0],
        "frequency_mean": [8.0, 1.33],
        "monetary_mean": [516.67, 400.0],
    }
)
SCORES = pd.DataFrame(
    {
        "customer_id": [101, 102, 103, 104, 105, 106],
        "proba_90d": [0.9, 0.2, 0.1, 0.05, 0.6, 0.25],
        "segment": [0, 1, 1, 1, 0, 0],
        "monetary": [500.0, 300.0, 800.0, 100.0, 1000.0, 50.0],
        "monetary_net": [500.0, 300.0, 0.0, 100.0, 900.0, 50.0],  # 103 cancelled all
    }
)
TOP_PRODUCTS = pd.DataFrame(
    {
        "segment": [0, 0, 1],
        "rank": [1, 2, 1],
        "stock_code": ["B", "A", "E"],
        "description": ["BLUE LAMP", "RED MUG", "TEA SET"],
        "customer_share": [0.67, 1.0, 0.33],
        "preference": [1.5, 1.2, 2.0],
    }
)
TRANSITIONS = pd.DataFrame(
    {
        "segment_before": [-1, 0, 0, 1],
        "segment_now": [1, 0, 1, 1],
        "n_customers": [2, 2, 1, 1],
        "date_before": ["2011-09-11"] * 4,
        "date_now": ["2011-12-10"] * 4,
    }
)
# Customer card: 105 is regular (every 20 days), 103 overdue, 102 ordered once
CUSTOMER_PROFILES = pd.DataFrame(
    {
        "customer_id": [101, 102, 103, 104, 105, 106],
        "country": ["United Kingdom", "France", "Spain", "EIRE", "Germany", "Spain"],
        "first_order": ["2010-01-04"] * 6,
        "n_order_days": [10, 1, 2, 1, 6, 6],  # 105: 8 invoices on 6 days
        "usual_gap_days": [4.0, None, 100.0, None, 20.0, 15.0],
        "spend_12m": [500.0, 300.0, 0.0, 0.0, 400.0, 50.0],
        "spend_prev_12m": [0.0, 0.0, 800.0, 100.0, 600.0, 40.0],
        "q4_share": [0.2, 0.0, 0.0, 0.0, 0.1, 0.8],  # 106: mostly Oct-Dec
    }
)
CUSTOMER_PRODUCTS = pd.DataFrame(
    {
        "customer_id": [105, 105, 105, 105, 102],
        "rank": [1, 2, 3, 4, 1],
        "stock_code": ["A", "D", "E", "B", "E"],
        "n_orders": [5, 3, 2, 1, 1],
        "usual_gap_days": [20.0, 30.0, 30.0, None, None],
        "days_since": [10, 60, 90, 100, 300],  # D: 60 > 1.5 x 30, due again
    }
)
LOST_PRODUCTS = pd.DataFrame(
    {
        "customer_id": [105],
        "stock_code": ["E"],
        "n_orders": [4],
        "usual_gap_days": [30.0],
        "days_since": [90],
    }
)
MONTHLY = pd.DataFrame(
    {
        "month": ["2011-11", "2011-12"],
        "revenue": [1000.0, 200.0],
        "n_invoices": [10, 3],
        "n_customers": [8, 3],
        "complete": [True, False],
    }
)
MODEL_REPORT = {
    "pr": {
        "model": [{"x": 0.0, "y": 1.0}, {"x": 1.0, "y": 0.4}],
        "baseline": [{"x": 0.0, "y": 0.8}, {"x": 1.0, "y": 0.4}],
    },
    "roc": {
        "model": [{"x": 0.0, "y": 0.0}, {"x": 1.0, "y": 1.0}],
        "baseline": [{"x": 0.0, "y": 0.0}, {"x": 1.0, "y": 1.0}],
    },
    "calibration": [{"proba_mean": 0.2, "rate": 0.3, "n": 4, "ci95": 0.45}],
    "importances": [
        {"feature": "frequency", "importance": 0.6},
        {"feature": "recency", "importance": 0.4},
    ],
}
K_REPORT = {
    "k": 4,
    "metric": "silhouette, squared Euclidean distance (Spark default)",
    "scores": [{"k": 2, "silhouette": 0.6}, {"k": 3, "silhouette": 0.55}],
}
STATS = {
    "raw_rows": 10,
    "clean_rows": 8,
    "invoices": 4,
    "customers": 6,
    "products": 5,
    "rules": 5,
    "products_in_rules": 4,
    "first_date": "2010-01-04",
    "last_date": "2011-12-09",
    "quality": {
        "raw_rows": 10,
        "removed": {"drop_missing_required": 1, "drop_cancelled_orders": 1},
        "clean_rows": 8,
        "clean_rows_without_customer": 2,
    },
    "model": {
        "train_date": "2011-06-12",
        "test_date": "2011-09-10",
        "score_date": "2011-12-10",
        "horizon_days": 90,
        "n_train": 4,
        "n_test": 5,
        "positive_rate_train": 0.25,
        "positive_rate_test": 0.4,
        "pr_auc_model": 0.8,
        "roc_auc_model": 0.85,
        "pr_auc_baseline": 0.7,
        "roc_auc_baseline": 0.75,
        "mean_proba_test": 0.3,
    },
}

ORDERS = pd.DataFrame(
    {
        "customer_id": [101, 101, 103, 105, 105, 106],
        "day": ["2011-11-28", "2011-12-05", "2010-11-05", "2011-11-10"]
        + ["2011-11-30", "2011-11-20"],
        "amount": [200.0, 300.0, 0.0, 600.0, 300.0, 50.0],
    }
)


def sample_results() -> dict[str, Any]:
    """What pipeline.load reads from outputs/, as a fresh copy."""
    tables = {
        "customers": build_customers(SEGMENTS, SCORES, CUSTOMER_PROFILES),
        "customer_orders": ORDERS,
        "customer_products": CUSTOMER_PRODUCTS,
        "lost_products": LOST_PRODUCTS,
        "products": PRODUCTS,
        "rules": RULES,
        "segments": PROFILES,
        "segment_top_products": TOP_PRODUCTS,
        "segment_transitions": TRANSITIONS,
        "monthly_sales": MONTHLY,
    }
    return copy.deepcopy(
        {
            "tables": tables,
            "stats": STATS,
            "model_report": MODEL_REPORT,
            "k_report": K_REPORT,
        }
    )
