"""CSV text for a spreadsheet, without any cell it would run as a formula."""

import pandas as pd

# A spreadsheet runs a cell that starts with one of these as a formula (OWASP)
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def neutralize_formulas(table: pd.DataFrame) -> pd.DataFrame:
    """Prefix a quote to text cells a spreadsheet would run; numbers are kept."""
    safe = table.copy()
    for column in safe.columns[safe.dtypes == object]:
        safe[column] = safe[column].map(
            lambda v: (
                f"'{v}" if isinstance(v, str) and v.startswith(FORMULA_STARTS) else v
            )
        )
    return safe


def to_csv(table: pd.DataFrame) -> str:
    """Table as CSV text, safe to open in a spreadsheet."""
    return neutralize_formulas(table).to_csv(index=False)
