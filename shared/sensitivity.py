"""One-at-a-time sensitivity analysis: how far does the answer move?

A judge asked what happens if an input changes, and a single run cannot say.
A result is a point estimate; it carries no information about whether the
conclusion would survive a different assumption.

The method here is the standard one. Vary one parameter at a time, hold every
other at its base value, and record how far each named output moves. That
answers two questions a single run never can:

* **Which inputs actually matter.** If dropping carrying capacity by a tenth
  moves extinction risk thirty points while doubling the mutation rate moves it
  one, then habitat is the lever worth funding and genetics is not. That is a
  conservation decision, and it is invisible without this.
* **How much to trust the number.** A conclusion that flips when an input
  moves five percent is a different kind of claim from one that holds across
  the whole plausible range.

The ranking is the output, not the individual figures. A parameter that moves
nothing is reported with a swing of zero rather than omitted, because "we
tested it and it did not matter" and "we never tested it" are different
claims and a reader must be able to tell them apart.

One-at-a-time has a known limitation and it is recorded with every run: it
cannot see interactions. If two parameters only matter together, this method
reports both as unimportant. Saying so is part of reporting the result.
"""
from __future__ import annotations

LIMITATION = (
    "One-at-a-time sensitivity varies a single parameter while holding the "
    "rest at their base values, so it cannot detect interactions. Two inputs "
    "that only matter in combination will both look unimportant here. The "
    "ranking shows which parameters move the answer on their own, which is "
    "not the same as which parameters matter."
)


def _rel(base, other):
    """Relative swing, guarding the case where the base is zero."""
    if not isinstance(base, (int, float)) or not isinstance(other, (int, float)):
        return "unknown"
    if base == 0:
        return "unknown" if other == 0 else "undefined from a zero base"
    return round((other - base) / abs(base) * 100.0, 2)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def sweep(run_fn, base_payload, params, outputs, extract):
    """Vary each parameter to its low and high value and record the movement.

    run_fn(payload) -> result object
    base_payload    the run everything is compared against
    params          {name: (low, high)}
    outputs         {output_key: human label}
    extract(result, output_key) -> number or "unknown"

    Returns the base values, one row per parameter and output, and a ranking
    of parameters by the largest absolute swing any output showed.
    """
    base_result = run_fn(dict(base_payload))
    base_values = {k: extract(base_result, k) for k in outputs}

    rows, worst = [], {}
    for name, (low, high) in params.items():
        for side, value in (("low", low), ("high", high)):
            payload = dict(base_payload)
            payload[name] = value
            result = run_fn(payload)
            for key in outputs:
                got = extract(result, key)
                b = base_values[key]
                absolute = (round(got - b, 6) if _num(got) and _num(b) else "unknown")
                rows.append({
                    "parameter": name,
                    "side": side,
                    "parameter_base": base_payload.get(name, "unset"),
                    "parameter_value": value,
                    "output": key,
                    "output_label": outputs[key],
                    "base": b,
                    "result": got,
                    "absolute_swing": absolute,
                    "relative_swing_pct": _rel(b, got),
                })
                if _num(absolute):
                    prev = worst.get(name, 0.0)
                    worst[name] = max(prev, abs(absolute))
                else:
                    worst.setdefault(name, "unknown")

    # Rank by the largest movement any output showed. A parameter whose swings
    # could not be measured ranks last and says so, rather than ranking as
    # though it had no effect.
    measurable = {k: v for k, v in worst.items() if _num(v)}
    unmeasured = [k for k in worst if k not in measurable]
    order = sorted(measurable, key=lambda k: -measurable[k]) + sorted(unmeasured)

    ranking = []
    for i, name in enumerate(order, start=1):
        ranking.append({
            "rank": i,
            "parameter": name,
            "largest_swing": worst[name],
            "note": ("no measurable effect on any tracked output"
                     if _num(worst[name]) and worst[name] == 0
                     else ("could not be measured" if not _num(worst[name]) else "")),
        })

    return {
        "base": base_values,
        "rows": rows,
        "ranking": ranking,
        "runs": 1 + 2 * len(params),
        "limitation": LIMITATION,
    }


def tornado_chart(ranking, cid, title):
    """The ranking as a bar chart, which the existing chart code renders.

    A tornado chart is just a bar chart sorted by magnitude, so this writes no
    new rendering code and nothing in the interface has to change.
    """
    pts = [[r["parameter"], r["largest_swing"] if _num(r["largest_swing"]) else None]
           for r in ranking]
    return {
        "id": cid, "kind": "bar", "title": title,
        "x_label": "largest movement in any tracked output",
        "categories": [p[0] for p in pts],
        "series": [{"name": "largest swing",
                    "points": [[p[0], p[1]] for p in pts]}],
    }


def table(result, cid, label):
    """The full sweep as a table, ranked rows first."""
    order = {r["parameter"]: r["rank"] for r in result["ranking"]}
    rows = sorted(result["rows"],
                  key=lambda r: (order.get(r["parameter"], 999), r["output"], r["side"]))
    return {
        "id": cid, "label": label,
        "columns": ["rank", "parameter", "changed to", "output", "base",
                    "result", "absolute swing", "relative swing %"],
        "rows": [[order.get(r["parameter"], "?"), r["parameter"],
                  f"{r['side']}: {r['parameter_value']}", r["output_label"],
                  r["base"], r["result"], r["absolute_swing"],
                  r["relative_swing_pct"]] for r in rows],
    }


def summarise(result):
    """One sentence naming the lever, for a reader who stops after the heading."""
    rank = result.get("ranking") or []
    measurable = [r for r in rank if _num(r["largest_swing"]) and r["largest_swing"] != 0]
    if not measurable:
        return ("No parameter tested moved any tracked output. Either the result "
                "is insensitive across the range swept, or the range was too "
                "narrow to show an effect.")
    top = measurable[0]
    line = (f"'{top['parameter']}' moves the answer most: varying it across the "
            f"range swept changes a tracked output by up to {top['largest_swing']}.")
    flat = [r["parameter"] for r in rank
            if _num(r["largest_swing"]) and r["largest_swing"] == 0]
    if flat:
        line += (f" {len(flat)} parameter(s) moved nothing at all "
                 f"({', '.join(flat[:3])}), which is a result rather than an "
                 f"omission.")
    return line
