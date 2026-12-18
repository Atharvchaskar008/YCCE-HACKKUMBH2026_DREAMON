"""Run-local audit of existing filters. No payload changes or selection logic."""
from copy import deepcopy


class Criteria:
    def __init__(self):
        self._rows = {}
        self._locked = False

    def _declare(self, cid, rule, reason, **fields):
        if self._locked:
            raise RuntimeError("Declare all criteria before recording counts")
        if not all(x.strip() for x in (cid, rule, reason)) or cid in self._rows:
            raise ValueError("Criteria require unique IDs, rules and reasons")
        self._rows[cid] = dict(id=cid, rule=rule, reason=reason, cites=[cid + "-source"], **fields)

    def include(self, cid, rule, reason) -> None:
        self._declare(cid, rule, reason, passed=0, failed=0)

    def exclude(self, cid, rule, reason, unit) -> None:
        if not unit.strip():
            raise ValueError("Missing exclusion unit")
        self._declare(cid, rule, reason, unit=unit, removed=0)

    def record(self, cid, passed=0, failed=0, removed=0) -> None:
        row = self._rows[cid]
        counts = dict(passed=passed, failed=failed, removed=removed)
        for key, n in counts.items():
            if type(n) is not int or n < 0 or (n and key not in row):
                raise ValueError(f"Invalid {key} count for {cid}")
        self._locked = True
        for key, n in counts.items():
            if key in row:
                row[key] += n

    def report(self) -> dict:
        self._locked = True
        rows = list(self._rows.values())
        return deepcopy({"included": [r for r in rows if "passed" in r],
                         "excluded": [r for r in rows if "removed" in r],
                         "declared_before_run": True})

    def citations(self):
        # The frozen public envelope forwards citations but drops extension keys.
        result = []
        for row in self._rows.values():
            value = (f"{row['removed']} {row['unit']} removed" if "removed" in row
                     else f"{row['passed']} passed, {row['failed']} failed")
            result.append({"id": row["cites"][0], "kind": "computation",
                           "label": row["rule"], "value": value, "detail": row["reason"]})
        return result


def landscape_criteria():
    audit = Criteria()
    audit.include("HSI-known", "Include cells with measured or simulated suitability.",
                  "Unknown suitability provides no evidence of habitat quality.")
    audit.exclude("HSI-missing", "Omit cells without a suitability score.",
                  "Treating missing cells as unsuitable would bias area estimates.", "cells")
    audit.exclude("HSI-low", "Exclude scored cells below the initial suitability threshold from habitat.",
                  "Only cells meeting the scenario threshold count as suitable habitat.", "cells")
    return audit


def record_landscape(audit, total, unknown, suitable):
    audit.record("HSI-known", passed=total - unknown, failed=unknown)
    audit.record("HSI-missing", removed=unknown)
    audit.record("HSI-low", removed=total - unknown - suitable)
