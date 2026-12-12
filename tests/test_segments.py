"""Tests for pipeline.segments, on tiny hand-made DataFrames."""

import json
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest
from pyspark.ml.linalg import Vectors
from pyspark.sql import DataFrame, SparkSession

from pipeline.segments import (
    add_log_features,
    add_shares,
    compute_rfm,
    fit_kmeans,
    fit_scaler,
    k_report,
    name_segments,
    reference_date,
    scale_features,
    segments_before,
    silhouette,
    transition_counts,
)

CLEAN_SCHEMA = (
    "invoice string, quantity int, invoice_date timestamp, price double, "
    "customer_id int"
)


@pytest.fixture(scope="module")
def clean(spark: SparkSession) -> DataFrame:
    """Customer 100: 2 invoices (one with 2 lines); 200: 1 invoice; 1 unknown."""
    rows = [
        ("1", 2, datetime(2011, 12, 1, 10, 0), 1.5, 100),
        ("1", 4, datetime(2011, 12, 1, 10, 0), 2.0, 100),
        ("2", 1, datetime(2011, 12, 9, 12, 50), 10.0, 100),  # last invoice
        ("3", 3, datetime(2011, 11, 10, 9, 0), 1.0, 200),
        ("4", 5, datetime(2011, 12, 5, 9, 0), 1.0, None),
    ]
    return spark.createDataFrame(rows, CLEAN_SCHEMA)


def test_reference_date_is_day_after_last_invoice(clean: DataFrame) -> None:
    """Last invoice on 2011-12-09 12:50 -> reference date 2011-12-10."""
    assert reference_date(clean) == date(2011, 12, 10)


def test_compute_rfm(clean: DataFrame) -> None:
    """Recency in calendar days, distinct invoices, sum of quantity x price."""
    rfm = compute_rfm(clean, date(2011, 12, 10))
    rows = {r.customer_id: (r.recency, r.frequency, r.monetary) for r in rfm.collect()}
    # 100: 2 x 1.5 + 4 x 2.0 + 1 x 10.0 = 21.0 ; the unknown customer is dropped
    assert rows == {100: (1, 2, 21.0), 200: (30, 1, 3.0)}


def test_scale_features_centered_unit_variance(spark: SparkSession) -> None:
    """Each feature gets mean 0 and standard deviation 1 (withMean=True)."""
    rows = [(10, 0.7, 5.0), (40, 1.1, 6.0), (100, 2.4, 9.0), (300, 0.7, 4.0)]
    rfm = spark.createDataFrame(
        rows, "recency int, log_frequency double, log_monetary double"
    )
    x = np.array([r.features.toArray() for r in scale_features(rfm).collect()])
    assert x.mean(axis=0) == pytest.approx([0, 0, 0], abs=1e-9)
    assert x.std(axis=0, ddof=1) == pytest.approx([1, 1, 1])


def test_fit_kmeans_separates_two_groups(spark: SparkSession) -> None:
    """Two far-apart groups of points end up in two different clusters."""
    points = [(0.0, 0.0), (0.1, 0.2), (0.2, 0.1), (9.0, 9.0), (9.1, 9.2), (9.2, 9.1)]
    df = spark.createDataFrame([(Vectors.dense(p),) for p in points], ["features"])
    model = fit_kmeans(df, k=2)
    labels = [r.prediction for r in model.transform(df).collect()]
    assert len(set(labels[:3])) == 1 and len(set(labels[3:])) == 1
    assert labels[0] != labels[3]
    assert silhouette(model, df) > 0.9


def test_name_segments_ignores_cluster_numbers() -> None:
    """Names come from the profiles, whatever the KMeans cluster numbers."""
    profiles = pd.DataFrame(
        {
            "prediction": [0, 1, 2, 3],
            "recency_mean": [492.0, 48.0, 374.0, 73.0],
            "monetary_mean": [258.0, 8456.0, 1391.0, 763.0],
        }
    )
    named = name_segments(profiles)
    assert named["prediction"].tolist() == [1, 3, 2, 0]
    assert named["segment"].tolist() == [0, 1, 2, 3]
    assert named["segment_name"].tolist() == [
        "Champions",
        "Promising",
        "At risk",
        "Lost",
    ]


def test_name_segments_needs_four_clusters() -> None:
    """The naming rule is written for exactly 4 clusters."""
    profiles = pd.DataFrame({"prediction": [0, 1, 2], "recency_mean": [1.0, 2.0, 3.0]})
    with pytest.raises(ValueError):
        name_segments(profiles)


def test_add_shares() -> None:
    """Customer share from the counts; revenue share from mean x count."""
    profiles = pd.DataFrame({"n_customers": [1, 3], "monetary_mean": [300.0, 100.0]})
    shares = add_shares(profiles)
    assert shares["customer_share"].tolist() == [0.25, 0.75]
    assert shares["revenue_share"].tolist() == [0.5, 0.5]  # 300 vs 3 x 100


def test_k_report_is_json_ready() -> None:
    """numpy floats become plain floats; the k kept is written."""
    report = k_report({2: np.float64(0.6), 3: 0.5}, k=3)
    assert json.loads(json.dumps(report)) == report
    assert report["k"] == 3
    assert report["scores"] == [
        {"k": 2, "silhouette": 0.6},
        {"k": 3, "silhouette": 0.5},
    ]


def test_segments_before_uses_only_older_purchases(
    spark: SparkSession, clean: DataFrame
) -> None:
    """On 2011-11-20 only customer 200 had bought: 100 starts on 1 December."""
    rfm = add_log_features(compute_rfm(clean, date(2011, 12, 10)))
    scaler = fit_scaler(rfm)
    model = fit_kmeans(scaler.transform(rfm), k=2)
    ids = spark.createDataFrame([(0, 10), (1, 11)], "prediction int, segment int")
    rows = segments_before(clean, date(2011, 11, 20), scaler, model, ids).collect()
    assert [r.customer_id for r in rows] == [200]
    assert rows[0].segment_before in (10, 11)


def test_transition_counts_marks_new_customers() -> None:
    """Customer 3 had no segment before: counted from -1 (new customer)."""
    before = pd.DataFrame({"customer_id": [1, 2], "segment_before": [0, 3]})
    now = pd.DataFrame({"customer_id": [1, 2, 3], "segment": [0, 0, 1]})
    counts = transition_counts(before, now)
    assert counts.columns.tolist() == ["segment_before", "segment_now", "n_customers"]
    assert counts.values.tolist() == [[-1, 1, 1], [0, 0, 1], [3, 0, 1]]


def test_name_segments_lost_is_the_oldest_lapsed_group() -> None:
    """Of the 2 lapsed groups, the older one is Lost even if it spent a bit more.

    Measured on 2026-12-12: 105 days / £421 and 491 days / £521; by value the
    names were swapped ("At risk" for customers gone 491 days).
    """
    profiles = pd.DataFrame(
        {
            "prediction": [0, 1, 2, 3],
            "recency_mean": [41.0, 96.0, 491.0, 105.0],
            "monetary_mean": [12610.0, 1939.0, 521.0, 421.0],
        }
    )
    named = name_segments(profiles).set_index("prediction")["segment_name"]
    assert named.to_dict() == {0: "Champions", 1: "Promising", 3: "At risk", 2: "Lost"}
