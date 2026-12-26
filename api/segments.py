"""Customer groups: profiles, map and grid."""

import numpy as np
import pandas as pd

# RFM grid (D07b): recency in quintiles; frequency in fixed bands because
# 27.6 % of the customers have exactly 1 invoice (quintile edges would repeat)
RECENCY_QUINTILES = 5
FREQUENCY_EDGES = [0, 1, 2, 4, 9, np.inf]  # (0, 1], (1, 2], (2, 4], (4, 9], (9, inf)
FREQUENCY_BANDS = ["1", "2", "3-4", "5-9", "10+"]
SEED = 42  # sample of /segments/map


def radar_scores(customers: pd.DataFrame) -> pd.DataFrame:
    """Mean percentile rank (0-100) of each segment on 5 measures; higher = better."""
    ranks = pd.DataFrame(
        {
            "segment": customers["segment"],
            "score_recency": (-customers["recency"]).rank(pct=True),  # recent = high
            "score_frequency": customers["frequency"].rank(pct=True),
            "score_monetary": customers["monetary"].rank(pct=True),
            "score_basket": (customers["monetary"] / customers["frequency"]).rank(
                pct=True
            ),
            "score_repurchase": customers["proba_90d"].rank(pct=True),
        }
    )
    return (ranks.groupby("segment").mean() * 100).reset_index()


def segment_profiles(profiles: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    """Segment profiles plus median R, F, M and the 5 radar scores."""
    medians = customers.groupby("segment")[
        ["recency", "frequency", "monetary"]
    ].median()
    profiles = profiles.merge(medians.add_suffix("_median"), on="segment")
    profiles = profiles.merge(radar_scores(customers), on="segment")
    return profiles.sort_values("segment").reset_index(drop=True)


def frequency_band(frequency: pd.Series) -> pd.Series:
    """Number of invoices -> "1", "2", "3-4", "5-9" or "10+" (ordered category)."""
    return pd.cut(frequency, bins=FREQUENCY_EDGES, labels=FREQUENCY_BANDS)


def revenue_by_band(segments: pd.DataFrame) -> pd.DataFrame:
    """Customers and revenue of each segment, split by frequency band."""
    bands = segments.assign(frequency_band=frequency_band(segments["frequency"]))
    return (
        bands.groupby(["segment", "frequency_band"], observed=True)
        .agg(n_customers=("customer_id", "size"), revenue=("monetary", "sum"))
        .reset_index()
        .astype({"frequency_band": str})
    )


def rfm_grid(segments: pd.DataFrame) -> pd.DataFrame:
    """Customers per recency quintile (1 = most recent) and frequency band."""
    df = segments.assign(
        recency_quintile=pd.qcut(
            segments["recency"], RECENCY_QUINTILES, labels=False, duplicates="drop"
        )
        + 1,
        frequency_band=frequency_band(segments["frequency"]),
    )
    cells = ["recency_quintile", "frequency_band"]
    counts = df.groupby(cells, observed=False).size().rename("n_customers")
    ranges = df.groupby("recency_quintile")["recency"].agg(
        recency_min="min", recency_max="max"
    )
    # Most common segment of each cell (ties: smallest segment id)
    main = (
        df.groupby([*cells, "segment"], observed=True)
        .size()
        .rename("n")
        .reset_index()
        .sort_values(["n", "segment"], ascending=[False, True])
        .drop_duplicates(cells)
        .rename(columns={"segment": "top_segment"})
    )
    grid = counts.reset_index().merge(ranges.reset_index(), on="recency_quintile")
    grid = grid.merge(main[[*cells, "top_segment"]], on=cells, how="left")
    grid = grid.sort_values(cells).reset_index(drop=True)
    grid = grid.astype({"frequency_band": str})
    # object column: None stays None for an empty cell (a float column turns it to NaN)
    top = [None if pd.isna(value) else int(value) for value in grid["top_segment"]]
    return grid.assign(top_segment=pd.Series(top, dtype=object))


def sample_customers(segments: pd.DataFrame, n: int) -> pd.DataFrame:
    """About n customers, each segment keeping its share (fixed seed)."""
    frac = min(1.0, n / len(segments))
    return segments.groupby("segment").sample(frac=frac, random_state=SEED)
