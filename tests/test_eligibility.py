"""Eligibility is additive and counts must agree with the existing evidence."""
from importlib import import_module

import pytest

from server import FEATURES
from shared.eligibility import Criteria
from shared.envelope import digest, wrap


def test_counts_lock_declarations_and_preserve_zero():
    rules = Criteria()
    rules.include("in", "Keep known cells.", "Only known cells can be scored.")
    rules.exclude("out", "Exclude missing cells.", "Missing values cannot be scored.", "cells")
    rules.record("in", passed=2)
    rules.record("in", passed=1)
    rules.record("out", removed=0)
    with pytest.raises(RuntimeError):
        rules.include("late", "Late rule.", "Too late.")
    assert rules.report()["excluded"][0]["removed"] == 0
    assert rules.report()["included"][0]["passed"] == 3


def test_invalid_counts_and_duplicate_rules():
    rules = Criteria()
    rules.include("in", "Include observed cells.", "Known scores support comparisons.")
    with pytest.raises(ValueError):
        rules.include("in", "Repeat.", "Duplicate.")
    with pytest.raises(ValueError):
        rules.record("in", removed=1)
    with pytest.raises(ValueError):
        rules.record("in", failed=-1)


@pytest.mark.parametrize("name", sorted(FEATURES))
def test_registered_reports(name):
    payload = {"seed": 42}
    if name == "corridors":
        payload.update(seed=20260101, rows=18, cols=24, suitable_threshold=0.55)
    if name in ("pipeline", "population"):
        payload.update(replicates=8, generations=30)
    expected = digest({"feature": name, "seed": payload["seed"], "payload": payload})
    result = import_module(f"features.{name}.feature").run(payload)
    report = result["eligibility"]
    assert report["declared_before_run"] is True
    assert report["included"] and report["excluded"]
    wrapped = wrap(name, payload["seed"], payload, result, 0)
    assert wrapped["inputs_digest"] == expected
    sources = {c["id"] for c in wrapped["citations"]}
    rows = report["included"] + report["excluded"]
    assert len({row["id"] for row in rows}) == len(rows)
    for row in rows:
        assert row["reason"].strip() and row["rule"].strip()
        assert len(row["cites"]) == 1 and row["cites"][0] in sources
    for row in report["included"]:
        assert row["passed"] >= 0 and row["failed"] >= 0
    removed = {r["id"]: r["removed"] for r in report["excluded"]}
    metrics = {m["id"]: m["value"] for m in result["metrics"]}
    if name == "genomics":
        assert removed["GN-syn"] == metrics["GN-M6"]
        assert removed["GN-extra"] == 0
    elif name == "crispr":
        assert removed["CR-high"] == metrics["CR-M3"]
    elif name == "habitat":
        assert removed["HSI-missing"] == metrics["HA-M5"]
    elif name == "weaklinks":
        assert removed["HSI-missing"] == metrics["WL-M10"]
    elif name == "population":
        for arm in report["included"]:
            assert arm["passed"] + arm["failed"] == payload["replicates"]
            assert arm["failed"] == removed[arm["id"].replace("survived", "extinct")]
    elif name == "pipeline":
        assert {key.split("/")[0] for key in removed} == {"GEN", "CRI", "HAB", "POP"}


def test_unknown_and_below_threshold_are_disjoint():
    from features.critical_habitat.feature import run
    result = run({"grid": [[None, 0.49], [0.5, 0.8]], "suitable_threshold": 0.5})
    report = result["eligibility"]
    assert report["included"][0]["passed"] == 3
    assert {r["id"]: r["removed"] for r in report["excluded"]} == {
        "HSI-missing": 1, "HSI-low": 1, "CH-blocked": 0}
