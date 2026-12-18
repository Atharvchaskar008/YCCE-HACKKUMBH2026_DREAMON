"""Result envelope, digest and run identity. Lead-owned. Stdlib only."""
import hashlib
import json
import platform
import time
import uuid
from datetime import datetime, timezone

SCHEMA_REQUEST = "dreamon.request.v1"
SCHEMA_RESULT = "dreamon.result.v1"
CONTRACT_VERSION = "v2"
SCHEMA_ERROR = "dreamon.error.v1"

DEFAULT_SEED = 20260101

# v2: gates are now EARNED per run by the module that computes them, and each
# must carry evidence. There are no permanently-open project bans; a module that
# does the work reports "met" and a test proves it. See CONTRACT.md v2 s6.
KNOWN_GATES = {
    "molecular-comparison",
    "crispr-off-target-audit",
    "population-genetic-rescue",
    "climate-shock-coupling",
}


def validate_gates(gates):
    """A gate may only claim 'met' if it carries evidence. Raises ValueError."""
    for g in gates:
        if g.get("state") == "met" and not str(g.get("evidence", "")).strip():
            raise ValueError(
                f"gate {g.get('id')!r} claims state 'met' with no evidence field; "
                "a met gate must cite the measurement that proves it"
            )
    return gates


def canonical(obj) -> str:
    """Stable JSON text for digesting. Sorted keys, no incidental whitespace."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def digest(obj) -> str:
    return "sha256:" + hashlib.sha256(canonical(obj).encode("utf-8")).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_run_id(feature: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{feature}-{stamp}-{uuid.uuid4().hex[:6]}"


def wrap(feature: str, seed: int, payload: dict, body: dict, duration_ms: int) -> dict:
    """Wrap a feature's run() body in the frozen dreamon.result.v1 envelope."""
    gates = validate_gates(list(body.get("gates") or []))

    out = {
        "schema": SCHEMA_RESULT,
        "run_id": make_run_id(feature),
        "feature": feature,
        "seed": seed,
        "started_utc": utc_now(),
        "duration_ms": duration_ms,
        "inputs_digest": digest({"feature": feature, "seed": seed, "payload": payload}),
        "engine": f"python-{platform.python_version()}",
        "title": body.get("title", feature),
        "headline": body.get("headline", ""),
        "metrics": body.get("metrics") or [],
        "tables": body.get("tables") or [],
        "charts": body.get("charts") or [],
        "citations": body.get("citations") or [],
        "assumptions": body.get("assumptions") or [],
        "limitations": body.get("limitations") or [],
        "gates": gates,
    }

    # Two keys a module may add, carried through only when it actually set one.
    #
    # Until now wrap() copied a fixed list and silently dropped everything
    # else, so a module could compute something, return it, and have it thrown
    # away between the engine and the screen with nothing to show that it had
    # happened. Both of these were being lost that way: the eligibility report,
    # which is how a reader sees what a run excluded and why, and the handoff,
    # which is what one stage of the coupled pipeline passes to the next.
    #
    # They are added conditionally rather than defaulted to {} so that a run
    # which genuinely has neither does not grow two empty keys, and so that the
    # 74 saved analyses recorded before this change keep the exact shape they
    # were stored with.
    #
    # This does not touch inputs_digest. That is computed over
    # {feature, seed, payload} - the INPUTS - so adding an output key cannot
    # change the fingerprint of any run that already exists.
    for optional in ("eligibility", "handoff"):
        value = body.get(optional)
        if value:
            out[optional] = value

    return out


def error(code: str, message: str, field=None) -> dict:
    out = {"schema": SCHEMA_ERROR, "code": code, "message": message}
    if field is not None:
        out["field"] = field
    return out


class Timer:
    def __enter__(self):
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *a):
        self.ms = int((time.perf_counter() - self.t0) * 1000)
