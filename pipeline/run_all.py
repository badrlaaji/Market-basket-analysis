"""Run the whole pipeline: shop database -> results database.

Run: python -m pipeline.run_all (DATABASE_URL and LOAD_URL: see infra/make_env.sh)
"""

import time

from ml import repurchase
from pipeline import etl, export, ingest, load, rules, segments

STEPS = {
    "extract": ingest.main,
    "etl": etl.main,  # stops if it removes too many rows
    "rules": rules.main,
    "segments": segments.main,
    "repurchase": repurchase.main,  # needs the segments
    "export": export.main,  # needs the rules, segments and scores
    "load": load.main,  # one transaction: all or nothing
}


def main() -> None:
    """Run every step in order; a failure is recorded and stops the run."""
    url = load.load_url()  # fail now rather than after 10 minutes
    for name, step in STEPS.items():
        start = time.perf_counter()
        print(f"== {name}", flush=True)
        try:
            step()
        except Exception as error:
            load.record_failure(name, error, url)
            raise
        print(f"== {name}: {time.perf_counter() - start:.0f} s", flush=True)


if __name__ == "__main__":
    main()
