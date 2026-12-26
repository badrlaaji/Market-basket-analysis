"""Products and association rules: search, filters, suggestions for a basket."""

from collections.abc import Collection

import pandas as pd

from api.csv_export import to_csv

SCENARIOS = 3  # example baskets on /basket
SAME_RANGE_WORDS = 2  # "RED MUG TEA" and "RED MUG COFFEE" share 2 words
CSV_COLUMNS = ["antecedent", "antecedent_names", "consequent", "consequent_name"]
CSV_COLUMNS += ["support", "confidence", "lift"]


def same_range(names: list[str], name: str) -> bool:
    """True if one of the products shares 2 words or more with the suggested one."""
    words = set(name.lower().split())
    return any(
        len(words & set(other.lower().split())) >= SAME_RANGE_WORDS for other in names
    )


def add_names(rules: pd.DataFrame, names: dict[str, str]) -> pd.DataFrame:
    """Add product names to each rule, and a lower-case text for the search."""
    rules = rules.assign(antecedent=rules["antecedent"].map(list))  # ndarray -> list
    rules["antecedent_names"] = rules["antecedent"].map(
        lambda codes: [names.get(code, code) for code in codes]
    )
    rules["consequent_name"] = rules["consequent"].map(lambda c: names.get(c, c))
    rules["search_text"] = [
        " ".join([*codes, *labels, code, label]).lower()
        for codes, labels, code, label in zip(
            rules["antecedent"],
            rules["antecedent_names"],
            rules["consequent"],
            rules["consequent_name"],
        )
    ]
    rules["same_range"] = [
        same_range(labels, label)
        for labels, label in zip(rules["antecedent_names"], rules["consequent_name"])
    ]
    return rules


def basket_scenarios(rules: pd.DataFrame, k: int = SCENARIOS) -> pd.DataFrame:
    """Baskets of 2+ products that start the most rules; no product used twice."""
    multi = rules[rules["antecedent"].map(len) >= 2]
    grouped = (
        multi.assign(items=multi["antecedent"].map(tuple))
        .groupby("items")
        .agg(
            names=("antecedent_names", "first"),
            n_rules=("consequent", "size"),
            best_lift=("lift", "max"),
        )
        .reset_index()
        .sort_values(["n_rules", "best_lift"], ascending=False, kind="stable")
    )
    chosen, used = [], set()
    for row in grouped.itertuples():
        if used.isdisjoint(row.items):
            scenario = {"items": list(row.items), "names": row.names}
            chosen.append(scenario | {"n_rules": row.n_rules})
            used.update(row.items)
        if len(chosen) == k:
            break
    return pd.DataFrame(chosen, columns=["items", "names", "n_rules"])


def filter_rules(
    rules: pd.DataFrame,
    min_confidence: float,
    min_lift: float,
    product: str | None,
    sort: str,
    limit: int,
    other_range: bool = False,
) -> tuple[int, pd.DataFrame]:
    """Rules above both thresholds, optionally with a product; best first."""
    kept = rules[(rules["confidence"] >= min_confidence) & (rules["lift"] >= min_lift)]
    if other_range:
        kept = kept[~kept["same_range"]]
    if product and product.strip():
        text = product.strip().lower()
        kept = kept[kept["search_text"].str.contains(text, regex=False)]
    # Stable sort: ties keep the export order (lift, then confidence)
    kept = kept.sort_values(sort, ascending=False, kind="stable")
    return len(kept), kept.head(limit)


def rules_csv(rules: pd.DataFrame) -> str:
    """Rules as CSV text; multi-product antecedents joined with " + "."""
    table = rules[CSV_COLUMNS].assign(
        antecedent=rules["antecedent"].map(" + ".join),
        antecedent_names=rules["antecedent_names"].map(" + ".join),
    )
    return to_csv(table)


def search_products(products: pd.DataFrame, q: str, limit: int) -> pd.DataFrame:
    """Products whose code starts with q or whose name contains q; popular first."""
    text = q.strip().lower()
    if not text:
        return products.head(limit)  # most bought first
    by_code = products["stock_code"].str.lower().str.startswith(text)
    by_name = products["description"].str.lower().str.contains(text, regex=False)
    return products[by_code | by_name].head(limit)


def normalize_codes(items: list[str]) -> list[str]:
    """Trim and upper-case codes like the ETL; drop empty codes and repeats."""
    codes = [item.strip().upper() for item in items]
    return list(dict.fromkeys(code for code in codes if code))


def recommend(
    rules: pd.DataFrame, known_codes: Collection[str], items: list[str], k: int
) -> tuple[pd.DataFrame, list[str]]:
    """Top-k products for a basket, and the unknown codes that were ignored."""
    codes = normalize_codes(items)
    unknown = [code for code in codes if code not in known_codes]
    basket = set(codes) - set(unknown)
    covered = rules["antecedent"].map(lambda antecedent: set(antecedent) <= basket)
    matches = rules[covered & ~rules["consequent"].isin(basket)]
    # One line per product: keep the rule with the highest lift
    best = matches.sort_values("lift", ascending=False, kind="stable")
    best = best.drop_duplicates("consequent").head(k)
    # lift = P(B | basket) / P(B), so P(B) in all baskets = confidence / lift
    return best.assign(base_rate=best["confidence"] / best["lift"]), unknown
