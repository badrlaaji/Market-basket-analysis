"""Tests for pipeline.run_all: order of the steps, trace of a failure."""

import pytest

from pipeline import run_all


def test_a_failed_step_is_recorded_and_stops_the_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    done, failures = [], []

    def broken() -> None:
        raise ValueError("no sales")

    steps = {
        "extract": lambda: done.append("extract"),
        "etl": broken,
        "load": lambda: done.append("load"),
    }
    monkeypatch.setattr(run_all, "STEPS", steps)
    monkeypatch.setenv("LOAD_URL", "postgresql://results")
    monkeypatch.setattr(
        run_all.load,
        "record_failure",
        lambda step, error, url: failures.append((step, str(error), url)),
    )
    with pytest.raises(ValueError, match="no sales"):
        run_all.main()
    assert done == ["extract"]
    assert failures == [("etl", "no sales", "postgresql://results")]


def test_the_load_is_the_last_step() -> None:
    assert next(iter(run_all.STEPS)) == "extract"
    assert list(run_all.STEPS)[-1] == "load"
