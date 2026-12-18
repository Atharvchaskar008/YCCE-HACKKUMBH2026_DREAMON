"""Published thresholds, so a result can say whether a number is acceptable.

A judge asked how anyone is supposed to know whether a result is a good
outcome or a bad one, and we had no answer. We reported numbers and never said
what counted as acceptable. That is the difference between a calculator and
decision support.

Conservation genetics has published thresholds for exactly these questions, so
this module carries theirs rather than inventing any. Every entry names its
source and says why the line sits where it does, because a threshold a reader
cannot attribute is no better than a number we made up.

Two rules the rest of the project depends on:

* An unmeasured value is ``"unknown"`` and returns the verdict ``"unknown"``.
  It must never resolve to a pass. A missing measurement is not a good result.
* ``MARGINAL`` means within 10% of the line on the failing side. A population
  at Ne 47 against a floor of 50 has not met the criterion, but reporting it as
  a flat failure next to one at Ne 5 would hide the difference that matters to
  somebody deciding what to do next.
"""
from __future__ import annotations

ACCEPTABLE, MARGINAL, FAILS, UNKNOWN = "ACCEPTABLE", "MARGINAL", "FAILS", "unknown"

# How close to the line still counts as marginal rather than a flat failure.
MARGIN = 0.10

THRESHOLDS = {
    "ne_short_term": {
        "value": 50, "op": ">=", "unit": "Ne",
        "label": "Effective population size, short term",
        "source": "Franklin 1980 - the 50/500 rule",
        "why": ("Below an effective size of about 50, inbreeding depression "
                "becomes measurable within a few generations. This is the "
                "floor for surviving the next few decades, not for thriving."),
    },
    "ne_long_term": {
        "value": 500, "op": ">=", "unit": "Ne",
        "label": "Effective population size, long term",
        "source": "Franklin 1980; Frankham 2014 argues the figure should be 1000",
        "why": ("Below an effective size of about 500 a population loses "
                "adaptive variation to genetic drift faster than mutation "
                "replaces it, so it cannot adapt to a new disease or a "
                "changing climate."),
    },
    "inbreeding_f": {
        "value": 0.125, "op": "<", "unit": "F",
        "label": "Inbreeding coefficient",
        "source": "standard studbook practice for managed populations",
        "why": ("0.125 is the inbreeding coefficient of a first-cousin mating. "
                "It is the usual ceiling a breeding programme will accept "
                "before it intervenes."),
    },
    "he_retention": {
        "value": 0.90, "op": ">=", "unit": "fraction of starting He",
        "label": "Heterozygosity retained",
        "source": "CBSG / IUCN captive-breeding programme goal",
        "why": ("Retaining 90% of current heterozygosity over 100 years is the "
                "standard target for a managed population. Heterozygosity is "
                "genetic variety, and variety is the raw material for "
                "adapting to anything new."),
    },
    "guide_min_mismatch": {
        "value": 3, "op": ">=", "unit": "mismatches to the nearest off-target",
        "label": "Nearest off-target distance",
        "source": "standard CRISPR guide-design practice",
        "why": ("A guide whose nearest unintended match is within two "
                "mismatches is treated as unusable, because the enzyme "
                "tolerates that much difference and will cut there too. In a "
                "population of a few dozen animals there is no margin for an "
                "off-target cut."),
    },
    "guide_specificity": {
        "value": 0.80, "op": ">=", "unit": "aggregate specificity",
        "label": "Aggregate specificity",
        "source": "declared floor, following published aggregate-score practice",
        "why": ("An aggregate specificity below the floor means the guide's "
                "near-matches are collectively substantial even if no single "
                "one is close. This is our declared line, not a published "
                "one, and it is named as such."),
    },
}


def _is_unknown(measured) -> bool:
    if measured is None:
        return True
    if isinstance(measured, str):
        return True          # "unknown", or anything else non-numeric
    if isinstance(measured, bool):
        return True          # a boolean is not a measurement on these scales
    return False


def verdict(key: str, measured) -> dict:
    """Judge one measurement against its published threshold.

    Returns the verdict together with everything needed to argue with it: the
    line, who published it, and why it sits there. A verdict a reader cannot
    check is not decision support.
    """
    if key not in THRESHOLDS:
        raise ValueError(f"unknown threshold {key!r}; available: {sorted(THRESHOLDS)}")
    t = THRESHOLDS[key]
    out = {
        "key": key,
        "label": t["label"],
        "measured": measured,
        "threshold": t["value"],
        "op": t["op"],
        "unit": t["unit"],
        "source": t["source"],
        "why": t["why"],
        "margin": "unknown",
        "verdict": UNKNOWN,
    }

    if _is_unknown(measured):
        # A measurement we do not have cannot be a pass. Saying so explicitly
        # is the point: the alternative is a missing number quietly reading as
        # an acceptable one.
        out["note"] = ("Not measured in this run, so no verdict is possible. "
                       "An unmeasured value is never counted as a pass.")
        return out

    value, limit = float(measured), float(t["value"])
    if t["op"] == ">=":
        passed = value >= limit
        near = (not passed) and value >= limit * (1 - MARGIN)
        out["margin"] = round(value - limit, 6)
    elif t["op"] == "<":
        passed = value < limit
        near = (not passed) and value < limit * (1 + MARGIN)
        out["margin"] = round(limit - value, 6)
    else:                                    # pragma: no cover - guarded by data
        raise ValueError(f"unsupported operator {t['op']!r}")

    out["verdict"] = ACCEPTABLE if passed else (MARGINAL if near else FAILS)
    return out


def citation(key: str, cid: str) -> dict:
    """The threshold as a citation, so a verdict is traceable in the result."""
    t = THRESHOLDS[key]
    return {
        "id": cid, "kind": "assumption",
        "label": f"Decision threshold - {t['label']}",
        "value": f"{t['op']} {t['value']} {t['unit']}",
        "note": f"{t['why']} Source: {t['source']}.",
    }


def summarise(verdicts) -> str:
    """One sentence a non-specialist can read off a list of verdicts."""
    vs = list(verdicts)
    if not vs:
        return "No decision thresholds were applied to this run."
    fails = [v for v in vs if v["verdict"] == FAILS]
    marg = [v for v in vs if v["verdict"] == MARGINAL]
    unk = [v for v in vs if v["verdict"] == UNKNOWN]
    ok = [v for v in vs if v["verdict"] == ACCEPTABLE]

    if fails:
        worst = ", ".join(v["label"].lower() for v in fails[:3])
        return (f"{len(fails)} of {len(vs)} published criteria are not met "
                f"({worst}). This plan would not be accepted as it stands.")
    if marg:
        near = ", ".join(v["label"].lower() for v in marg[:3])
        return (f"Every criterion is met or close, but {len(marg)} sits within "
                f"10% of its limit ({near}). Treat the margin as thin.")
    if unk and not ok:
        return (f"None of the {len(vs)} criteria could be judged, because the "
                "measurements they need were not produced by this run.")
    tail = f" {len(unk)} could not be judged." if unk else ""
    return f"All {len(ok)} published criteria are met.{tail}"
