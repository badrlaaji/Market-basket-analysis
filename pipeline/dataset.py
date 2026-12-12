"""Read dataset.toml: where the shop's sales are and what their columns are called."""

import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATASET_TOML = ROOT / "dataset.toml"

# Names used by the whole pipeline, whatever the shop calls them
STANDARD_COLUMNS = [
    "invoice", "stock_code", "description", "quantity",
    "invoice_date", "price", "customer_id", "country",
]  # fmt: skip
REQUIRED_COLUMNS = ["invoice", "stock_code", "quantity", "invoice_date", "price"]
SOURCES = ("excel", "csv", "postgres")


def check_dataset(dataset: dict[str, Any]) -> None:
    """Stop with a clear message if the source or a required column is missing."""
    source = dataset.get("source", {})
    if source.get("type") not in SOURCES:
        raise ValueError(f"[source] type must be one of {SOURCES}")
    key = "query" if source["type"] == "postgres" else "path"
    if key not in source:
        raise ValueError(f"[source] {key} is required for type {source['type']!r}")
    missing = [
        name for name in REQUIRED_COLUMNS if name not in dataset.get("columns", {})
    ]
    if missing:
        raise ValueError(f"[columns] no shop column given for {missing}")
    unknown = sorted(set(dataset["columns"]) - set(STANDARD_COLUMNS))
    if unknown:
        raise ValueError(f"[columns] unknown standard names {unknown}")


def load_dataset(path: Path = DATASET_TOML) -> dict[str, Any]:
    """Read and check the dataset description."""
    with path.open("rb") as file:
        dataset = tomllib.load(file)
    check_dataset(dataset)
    return dataset
