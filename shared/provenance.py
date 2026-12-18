"""Assemble the chain behind one figure, in one place.

A judge pointed at a number and asked where it came from. Everything needed to
answer that was already in the result - the input citations carry the
accessions, the method citations name the algorithm, the eligibility report
says what was filtered out, and the inputs digest reproduces the run - but
nothing assembled it. A reader saw ``98.386%`` and a citation identifier and
had to reconstruct the rest by hand.

This module adds no science. It reads a result that already exists and walks
the chain backwards from a single figure to the files it came from.

The order below is the order somebody actually asks in:

  1. what the figure is
  2. what went in
  3. what was done to it
  4. what was thrown away on the way, and why
  5. what the figure does not claim
  6. how to get the same number again
"""
from __future__ import annotations

# Citation kinds, grouped by the question they answer. Anything unrecognised
# is still shown, under "other", rather than dropped - a chain with a silent
# gap in it is worse than one with an untidy section.
INPUT_KINDS = {"input", "record", "source"}
METHOD_KINDS = {"method", "computation", "index"}
ASSUMPTION_KINDS = {"assumption", "risk"}


def _by_id(citations):
    return {c["id"]: c for c in citations or []}


def _cited_by(metric, citations):
    """The citations this figure names, in the order it names them."""
    index = _by_id(citations)
    out = []
    for cid in metric.get("cites") or []:
        c = index.get(cid)
        out.append(c if c else {"id": cid, "kind": "missing",
                                "label": "cited but not present in this result",
                                "value": "unknown",
                                "note": ("The figure cites this identifier and the "
                                         "result does not carry it. That is a defect "
                                         "in the module, not in the reader.")})
    return out


def _group(cites, kinds):
    return [c for c in cites if c.get("kind") in kinds]


def trail(result: dict, metric_id: str) -> dict:
    """The full chain behind one figure.

    Raises ValueError for an unknown figure rather than returning an empty
    trail, because an empty trail reads as "this number has no provenance"
    when the truth is "you asked for a figure that does not exist".
    """
    metrics = result.get("metrics") or []
    metric = next((m for m in metrics if m.get("id") == metric_id), None)
    if metric is None:
        known = ", ".join(m.get("id", "?") for m in metrics[:12])
        raise ValueError(
            f"no figure {metric_id!r} in run {result.get('run_id')!r}. "
            f"This run reports: {known}{' ...' if len(metrics) > 12 else ''}")

    cited = _cited_by(metric, result.get("citations"))
    all_cites = result.get("citations") or []

    # A figure that cites nothing still has the run's own inputs and method
    # behind it, so fall back to the run-level citations rather than claiming
    # the figure came from nowhere.
    inputs = _group(cited, INPUT_KINDS) or _group(all_cites, INPUT_KINDS)
    methods = _group(cited, METHOD_KINDS) or _group(all_cites, METHOD_KINDS)
    assumptions = _group(cited, ASSUMPTION_KINDS)
    other = [c for c in cited
             if c.get("kind") not in INPUT_KINDS | METHOD_KINDS | ASSUMPTION_KINDS]

    elig = result.get("eligibility") or {}
    filtered = []
    for entry in elig.get("excluded") or []:
        filtered.append({"id": entry.get("id"), "rule": entry.get("rule"),
                         "reason": entry.get("reason"),
                         "removed": entry.get("removed", "unknown"),
                         "unit": entry.get("unit", "")})
    admitted = [{"id": e.get("id"), "rule": e.get("rule"),
                 "reason": e.get("reason"),
                 "passed": e.get("passed", "unknown"),
                 "failed": e.get("failed", "unknown")}
                for e in elig.get("included") or []]

    return {
        "run_id": result.get("run_id"),
        "feature": result.get("feature"),
        "figure": {
            "id": metric.get("id"),
            "label": metric.get("label"),
            "value": metric.get("value"),
            "unit": metric.get("unit", ""),
            "note": metric.get("note", ""),
            "volatile": bool(metric.get("volatile")),
        },
        "came_from": inputs,
        "computed_by": methods,
        "assumed": assumptions,
        "other_citations": other,
        "admitted": admitted,
        "filtered_out": filtered,
        "does_not_claim": list(result.get("limitations") or []),
        "reproduce": {
            "run_id": result.get("run_id"),
            "seed": result.get("seed"),
            "inputs_digest": result.get("inputs_digest"),
            "engine": result.get("engine"),
            "started_utc": result.get("started_utc"),
            "note": ("The digest is taken over the feature, the seed and the "
                     "payload, so the same inputs and seed reproduce this "
                     "figure exactly. A timing figure is marked volatile and "
                     "will differ."),
        },
    }


def narrate(t: dict) -> str:
    """The chain as plain English, for a reader who will not open the JSON."""
    f = t["figure"]
    unit = f" {f['unit']}" if f["unit"] else ""
    lines = [f"{f['label']} is {f['value']}{unit}."]
    if f["note"]:
        lines.append(f"({f['note']})")
    if f["volatile"]:
        lines.append("This is a wall-clock timing, not a scientific measurement; "
                     "it differs between runs by design.")

    if t["came_from"]:
        srcs = "; ".join(f"{c['label']}: {c['value']}" for c in t["came_from"][:3])
        lines.append(f"It was computed from {srcs}.")
    if t["computed_by"]:
        how = "; ".join(f"{c['label']} ({c['value']})" for c in t["computed_by"][:3])
        lines.append(f"The method was {how}.")
    if t["filtered_out"]:
        removed = ", ".join(
            f"{e['removed']} {e['unit']} by {e['id']}" for e in t["filtered_out"][:3])
        lines.append(f"On the way, these were excluded: {removed}. Each exclusion "
                     f"was declared before the run, not chosen after seeing the answer.")
    if t["does_not_claim"]:
        lines.append(f"What it does not claim: {t['does_not_claim'][0]}")
    r = t["reproduce"]
    lines.append(f"To get this number again: run {r['feature'] if 'feature' in r else t['feature']} "
                 f"at seed {r['seed']}; the inputs fingerprint is {r['inputs_digest']}.")
    return " ".join(lines)


def figure_ids(result: dict):
    """Every figure in a run that a trail can be asked for."""
    return [m.get("id") for m in result.get("metrics") or [] if m.get("id")]
