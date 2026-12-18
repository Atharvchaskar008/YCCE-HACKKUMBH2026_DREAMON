#!/usr/bin/env python3
"""DREAMON as an MCP server - the same engines, addressable by an assistant.

Why this exists
---------------
A conservation department does not want a chatbot's opinion about tiger
genetics. It wants the arithmetic, with the provenance attached. This server
lets an MCP-capable assistant *call* DREAMON instead of describing it: the
assistant chooses which module to run and with what inputs, and what comes back
is the identical `dreamon.result.v1` envelope the web dashboard renders -
metrics, citations, gates, assumptions, limitations and an `inputs_digest`.

So the division of labour is explicit and enforced by the architecture:

    the assistant decides what to ask,
    Python decides what is true.

An assistant talking to this server cannot invent a measurement, because it
never computes one. If it reports a number, that number came out of
`features/<module>/feature.py` and can be reproduced from the same seed.

Design notes
------------
* **No new dependency.** This speaks MCP over stdio as line-delimited JSON-RPC
  2.0 using nothing but the standard library, so a department can run it on an
  air-gapped machine with a bare Python install. The official `mcp` SDK is not
  required and is not imported.
* **No fork of the science.** Every tool delegates to the registry, loader and
  run store already used by `server.py`, imported from it rather than copied.
  There is exactly one definition of what a DREAMON run is, so the web UI, the
  CLI evaluator and this server cannot drift apart or disagree about a figure.
* **Nothing is touched.** `server.py`, `web/` and `run_eval.py` are unchanged;
  this is an additional front door onto the same building.
* **On-premise by default.** No telemetry, no outbound call. The one optional
  network path in the whole project is the plain-English narration layer, and
  `explain_run` keeps its number-verification guard, so even that cannot put an
  unchecked figure in front of an officer.

Run it
------
    python mcp_server.py            # speaks MCP on stdin/stdout

Register it with any MCP client, by adding it to that client's server config:

    {"mcpServers": {"dreamon": {"command": "python",
                                "args": ["C:/path/to/mcp_server.py"]}}}
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# The canonical registry, feature loader and immutable run store - imported,
# not reimplemented, so an MCP run is the same object as a dashboard run.
import server as dreamon  # noqa: E402
from shared.envelope import CONTRACT_VERSION, SCHEMA_RESULT, Timer, wrap  # noqa: E402
from shared.narrate import deterministic_briefing, narrate  # noqa: E402
from shared.provenance import figure_ids, narrate as narrate_trail, trail  # noqa: E402

SERVER_NAME = "dreamon"
SERVER_VERSION = "1.1.0"
PROTOCOL_VERSION = "2025-06-18"


# --------------------------------------------------------------------------
# Tool surface. Each entry names the module it delegates to, so the mapping
# from an assistant's request to a file on disk is never ambiguous.
# --------------------------------------------------------------------------

def _seq_schema(*fields: str) -> dict:
    props = {
        "seed": {"type": "integer",
                 "description": "Seed for reproducibility. The same seed and the "
                                "same inputs always give the same result."},
    }
    for f in fields:
        props[f] = {"type": "string",
                    "description": f"FASTA text for {f.replace('_', ' ')}. "
                                   "Leave empty to use the module's cached fixture."}
    return {"type": "object", "properties": props, "required": []}


TOOLS = [
    {
        "name": "compare_orthologs",
        "feature": "genomics",
        "title": "Compare two versions of the same gene",
        "description": (
            "Align an endangered animal's copy of a gene against a healthy relative's copy, "
            "find every position where they differ, and sort those differences into the ones "
            "that change the resulting protein and the ones that are silent. Returns sequence "
            "identity, substitution and indel counts, transition/transversion ratio, and a "
            "ranked shortlist of protein-changing differences with donor alleles. Supply real "
            "FASTA for a real comparison; with no input it runs the cached synthetic fixture "
            "and says so in its limitations."
        ),
        "inputSchema": _seq_schema("surrogate_fasta", "target_fasta"),
    },
    {
        "name": "audit_crispr_offtargets",
        "feature": "crispr",
        "title": "Audit where a proposed edit could cut by mistake",
        "description": (
            "Scan a genomic locus for PAM sites, score candidate guides for on-target "
            "activity and specificity, and search the locus for near-matches that a guide "
            "could cut unintentionally. Returns the off-target hits by mismatch count, a "
            "per-guide risk band, and a minimal collision-free multiplex set. This is a "
            "SAFETY AUDIT: it reports hazards in a proposed guide. It does not instruct "
            "anyone to perform an edit, and its scores are declared-weight reimplementations "
            "of published scoring forms, not calibrated predictions of real cutting efficiency."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "genome_fasta": {"type": "string",
                                 "description": "FASTA of the locus to scan. Empty uses the "
                                                "cached synthetic genome with planted decoys."},
                "guides": {"type": "string",
                           "description": "Comma- or space-separated 20 nt guides. "
                                          "Empty selects candidates automatically."},
                "pam": {"type": "string", "enum": ["NGG", "NG", "NGA", "TTTV"],
                        "description": "PAM motif; scanned on both strands."},
                "seed": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "simulate_habitat_warming",
        "feature": "habitat",
        "title": "Map where a species could still live, now and warmer",
        "description": (
            "Score a landscape grid for habitat suitability from temperature, rainfall and "
            "elevation, then re-score it under a warming and drying shock, and report what "
            "was lost. Returns suitable area before and after, connectivity, patch structure, "
            "thermal stress and the carrying capacity the land can support - which is the "
            "ceiling on any rescue plan. Cells that were never surveyed are reported as "
            "unknown and excluded from every area total; they are never counted as zero."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "delta_temp": {"type": "number",
                               "description": "Warming applied, in degrees C (e.g. 2.5)."},
                "custom_grid_json": {"type": "string",
                                     "description": "A grid in DREAMON's grid format. Empty "
                                                    "uses the module's default landscape."},
                "seed": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "inspect_wildlife_crossings",
        "feature": "critical_habitat",
        "title": "Inspect critical habitat and wildlife crossings",
        "description": (
            "Find critical cells on a synthetic habitat map and compare connectivity "
            "before and after a highway or wildlife crossing. Coordinates are zero-based."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "string", "enum": ["bridge", "alternatives", "continuous",
                                                     "fragmented", "unknown"]},
                "seed": {"type": "integer"},
                **{name: {"type": "array", "items": {"type": "array", "minItems": 2,
                          "maxItems": 2, "items": {"type": "integer", "minimum": 0}}}
                   for name in ("highway", "crossings", "overpasses")},
            },
        },
    },
    {
        "name": "find_habitat_weaklinks",
        "feature": "weaklinks",
        "title": "Find the patches holding the habitat network together",
        "description": (
            "Treat the habitat as a network and find the load-bearing patches: the cells "
            "whose loss would split one connected landscape into pieces that can no longer "
            "reach each other. These are the places to protect first, because reconnecting "
            "a network after it breaks costs far more than keeping it whole."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "custom_grid_json": {"type": "string"},
                "seed": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "plan_wildlife_corridors",
        "feature": "corridors",
        "title": "Plan the cheapest route to reconnect separated habitat",
        "description": (
            "Given habitat patches that no longer touch, find the least-cost strip of ground "
            "to restore so animals can cross between them again. Costs are relative and are "
            "for comparing candidate routes against each other; they are not a construction "
            "estimate."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "custom_grid_json": {"type": "string"},
                "seed": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "optimize_population_rescue",
        "feature": "population",
        "title": "Simulate which rescue plan leaves the most animals alive",
        "description": (
            "Simulate decades of breeding from a small founder group, running several rescue "
            "strategies side by side - no intervention, introducing unrelated animals, "
            "choosing breeding pairs to minimise relatedness, and combinations. Returns the "
            "share of replicate populations that went extinct under each strategy, plus "
            "genetic variety (heterozygosity) and inbreeding over time. Seeded, so two people "
            "can check each other's run."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "replicates": {"type": "integer",
                               "description": "Independent populations per strategy. More is "
                                              "steadier and slower; 20 is the default."},
                "generations": {"type": "integer"},
                "founders": {"type": "integer"},
                "carrying_capacity": {"type": "integer",
                                      "description": "How many animals the land supports. Take "
                                                     "this from simulate_habitat_warming to "
                                                     "couple the two models."},
                "seed": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "run_coupled_rescue_pipeline",
        "feature": "pipeline",
        "title": "Run the whole chain and hand each stage to the next",
        "description": (
            "The flagship: run genomics, then the CRISPR safety audit, then habitat under "
            "warming, then the population simulation - each stage passing its result forward, "
            "so the rescue plan is judged inside the habitat that will actually exist. "
            "Returns a stage ledger recording exactly what each stage handed on. This is the "
            "coupling that the separate tools cannot show: a plan that looks sound on the DNA "
            "alone can still fail because there is nowhere left to put the animals."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "delta_temp": {"type": "number"},
                "replicates": {"type": "integer"},
                "seed": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "explain_run",
        "feature": None,
        "title": "Explain a saved run in plain English",
        "description": (
            "Turn a saved run into plain English for a reader with no biology training. The "
            "wording may be generated, but the numbers are not: the narration layer receives "
            "only figures that were already computed plus the explicit list of numbers it may "
            "write, and its output is then checked against that list. A reply containing any "
            "number not in the computed result is discarded and replaced by a briefing written "
            "offline from the same figures. Set offline=true to force the offline briefing and "
            "make no network call at all."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string",
                           "description": "The run_id returned by any DREAMON tool."},
                "offline": {"type": "boolean",
                            "description": "Force the deterministic offline briefing."},
            },
            "required": ["run_id"],
        },
    },
    {
        "name": "explain_figure",
        "feature": None,
        "title": "Show where one number came from",
        "description": (
            "Walk the chain backwards from a single figure in a saved run to the files "
            "it came from: the input accessions, the method and its parameters, the "
            "eligibility criteria that applied and what each one removed, what the "
            "figure does not claim, and the seed and digest that reproduce it. Use "
            "this whenever you are about to quote a number - it is how you can say "
            "where the number came from rather than only what it is. Omit figure_id "
            "to list the figures a run reports."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string",
                           "description": "The run_id returned by any DREAMON tool."},
                "figure_id": {"type": "string",
                              "description": "A metric id such as GN-M1. Omit to list "
                                             "what this run reports."},
            },
            "required": ["run_id"],
        },
    },
    {
        "name": "list_runs",
        "feature": None,
        "title": "List saved runs",
        "description": (
            "List the runs saved on this machine, most recent last. Saved runs are immutable: "
            "once written they are never modified, so a figure quoted in a report can always "
            "be traced back to the run that produced it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer"}},
            "required": [],
        },
    },
]

TOOL_BY_NAME = {t["name"]: t for t in TOOLS}


# --------------------------------------------------------------------------
# Resources: read-only provenance an assistant can cite.
# --------------------------------------------------------------------------

STATIC_RESOURCES = [
    {
        "uri": "dreamon://datasets/real",
        "name": "Real datasets and their provenance",
        "description": "Ensembl TRPV3 orthologs and the Central India GBIF/ERA5 grid, with "
                       "accessions, coordinates and the checks that prove them genuine.",
        "mimeType": "text/markdown",
        "path": "real_data/inputdata.md",
    },
    {
        "uri": "dreamon://datasets/real/results",
        "name": "Measured results on the real datasets",
        "description": "What the engines produced when run against the real data.",
        "mimeType": "text/markdown",
        "path": "real_data/outputdata.md",
    },
    {
        "uri": "dreamon://evaluation",
        "name": "Evaluation report",
        "description": "Accuracy on planted ground truth, benchmarks and honest gaps.",
        "mimeType": "text/markdown",
        "path": "EVAL_REPORT.md",
    },
    {
        "uri": "dreamon://brief",
        "name": "Plain-English brief",
        "description": "The whole project explained without biology jargon.",
        "mimeType": "text/markdown",
        "path": "docs/MENTOR_BRIEF.md",
    },
]


def _contract_resource() -> str:
    built = [f for f in dreamon.FEATURES
             if (ROOT / "features" / f / "feature.py").exists()]
    return json.dumps({
        "schema": SCHEMA_RESULT,
        "contract_version": CONTRACT_VERSION,
        "default_seed": dreamon.DEFAULT_SEED,
        "modules_registered": sorted(dreamon.FEATURES),
        "modules_built": sorted(built),
        "guarantees": [
            "Every figure is computed by Python from the inputs shown; no figure is "
            "produced by a language model.",
            "Every run carries an inputs_digest, so the same inputs and seed reproduce "
            "the same result.",
            "A scientific gate may only claim 'met' if it carries the measurement that "
            "proves it; this is enforced in code.",
            "A missing value is reported as 'unknown' and never as zero.",
            "A result with no citations is refused rather than returned.",
            "Saved runs are immutable once written.",
        ],
    }, indent=2)


# --------------------------------------------------------------------------
# Execution
# --------------------------------------------------------------------------

def _execute_feature(fid: str, args: dict) -> dict:
    """Run a module exactly as the web server does, and save the run."""
    payload = {k: v for k, v in (args or {}).items() if k != "seed" and v is not None}
    try:
        seed = int(args.get("seed", dreamon.DEFAULT_SEED))
    except (TypeError, ValueError):
        raise ValueError("seed must be an integer")
    payload["seed"] = seed

    mod = dreamon.load_feature(fid)
    with Timer() as t:
        out = mod.run(payload)
    if not isinstance(out, dict):
        raise ValueError(f"features/{fid}/feature.py returned {type(out).__name__}")
    if not out.get("citations"):
        raise ValueError(f"features/{fid} returned a result with no citations; "
                         "the contract requires at least one")
    return dreamon.STORE.save(wrap(fid, seed, payload, out, t.ms))


def _digest_for_assistant(result: dict) -> str:
    """A compact, honest summary so an assistant reads the result, not the JSON."""
    lines = [
        f"# {result.get('title') or result.get('feature')}",
        "",
        result.get("headline") or "",
        "",
        f"run_id: {result.get('run_id')}",
        f"seed: {result.get('seed')}  |  inputs_digest: {result.get('inputs_digest')}",
        "",
        "## Measurements",
    ]
    for m in result.get("metrics") or []:
        unit = f" {m.get('unit')}" if m.get("unit") else ""
        flag = "  [timing, not science]" if m.get("volatile") else ""
        lines.append(f"- {m.get('id')} {m.get('label')}: {m.get('value')}{unit}{flag}")

    gates = result.get("gates") or []
    if gates:
        lines += ["", "## Scientific checks"]
        for g in gates:
            lines.append(f"- {g.get('id')}: {g.get('state')} - {g.get('evidence', '')}")

    elig = result.get("eligibility") or {}
    if elig.get("included") or elig.get("excluded"):
        lines += ["", "## What was included, and what was left out",
                  "(declared before the run, not chosen after seeing the answer)"]
        for e in elig.get("included") or []:
            lines.append(f"- INCLUDED {e.get('id')}: {e.get('rule')} "
                         f"[{e.get('passed', 0)} passed, {e.get('failed', 0)} failed] "
                         f"- {e.get('reason', '')}")
        for e in elig.get("excluded") or []:
            lines.append(f"- EXCLUDED {e.get('id')}: {e.get('rule')} "
                         f"[removed {e.get('removed', 0)} {e.get('unit', '')}] "
                         f"- {e.get('reason', '')}")

    lims = result.get("limitations") or []
    if lims:
        lines += ["", "## What this does NOT claim"]
        lines += [f"- {x}" for x in lims]

    hand = result.get("handoff")
    if hand:
        lines += ["", "## Handed to the next stage",
                  "```json", json.dumps(hand, indent=2)[:1500], "```"]

    lines += ["", "Full envelope available as resource "
                  f"dreamon://runs/{result.get('run_id')}"]
    return "\n".join(lines)


def call_tool(name: str, args: dict) -> dict:
    spec = TOOL_BY_NAME.get(name)
    if spec is None:
        raise ValueError(f"unknown tool {name!r}; available: {sorted(TOOL_BY_NAME)}")

    if name == "list_runs":
        limit = int((args or {}).get("limit") or 25)
        runs = dreamon.STORE.list()[-limit:]
        body = ["# Saved runs", ""]
        for r in runs:
            body.append(f"- {r.get('run_id')} | {r.get('feature')} | seed {r.get('seed')} "
                        f"| {r.get('started_utc')}")
        if not runs:
            body.append("(none yet)")
        if not dreamon.STORE.persistent:
            body += ["", "NOTE: this host has no writable disk, so runs are kept in memory "
                         "for the life of the process only."]
        return {"content": [{"type": "text", "text": "\n".join(body)}]}

    if name == "explain_figure":
        rid = (args or {}).get("run_id")
        run = dreamon.STORE.get(rid)
        if not run:
            raise ValueError(f"no saved run {rid!r}. Call list_runs to see what exists.")
        fid = (args or {}).get("figure_id")
        if not fid:
            ids = figure_ids(run)
            return {"content": [{"type": "text", "text":
                    f"Run {rid} reports these figures: {', '.join(ids)}. "
                    f"Ask again with one of them as figure_id."}]}
        t = trail(run, fid)
        lines = [f"# Where {t['figure']['label']} came from", "", narrate_trail(t), ""]
        if t["came_from"]:
            lines += ["## Inputs"]
            lines += [f"- {c['label']}: {c['value']}" for c in t["came_from"]]
        if t["computed_by"]:
            lines += ["", "## Method"]
            lines += [f"- {c['label']}: {c['value']}" for c in t["computed_by"]]
        if t["filtered_out"]:
            lines += ["", "## Excluded on the way (declared before the run)"]
            lines += [f"- {e['id']}: removed {e['removed']} {e['unit']} - {e['reason']}"
                      for e in t["filtered_out"]]
        if t["does_not_claim"]:
            lines += ["", "## What this figure does NOT claim"]
            lines += [f"- {x}" for x in t["does_not_claim"][:4]]
        r = t["reproduce"]
        lines += ["", "## Reproduce",
                  f"seed {r['seed']} | digest {r['inputs_digest']} | {r['engine']}"]
        return {"content": [{"type": "text", "text": "\n".join(lines)}],
                "structuredContent": t}

    if name == "explain_run":
        rid = (args or {}).get("run_id")
        run = dreamon.STORE.get(rid)
        if not run:
            raise ValueError(f"no saved run {rid!r}. Call list_runs to see what exists.")
        out = deterministic_briefing(run) if (args or {}).get("offline") else narrate(run)
        text = [f"# {out['title']}", "", f"**{out['question']}**", "",
                f"**What this lab does.** {out['what_it_does']}", "",
                f"**Why it matters.** {out['why_it_matters']}", ""]
        text += list(out["briefing"])
        text += ["", f"**How to read it.** {out['how_to_read_it']}", "",
                 f"_{out['mode_label']}_"]
        if out.get("fallback_reason"):
            text.append(f"_{out['fallback_reason']}_")
        text.append(f"_{out['disclaimer']}_")
        return {"content": [{"type": "text", "text": "\n".join(text)}]}

    result = _execute_feature(spec["feature"], args or {})
    return {
        "content": [{"type": "text", "text": _digest_for_assistant(result)}],
        "structuredContent": result,
    }


def read_resource(uri: str) -> dict:
    if uri == "dreamon://contract":
        return {"contents": [{"uri": uri, "mimeType": "application/json",
                              "text": _contract_resource()}]}
    if uri.startswith("dreamon://runs/"):
        rid = uri[len("dreamon://runs/"):]
        run = dreamon.STORE.get(rid)
        if not run:
            raise ValueError(f"no saved run {rid!r}")
        return {"contents": [{"uri": uri, "mimeType": "application/json",
                              "text": json.dumps(run, indent=2)}]}
    for r in STATIC_RESOURCES:
        if r["uri"] == uri:
            f = ROOT / r["path"]
            if not f.is_file():
                raise ValueError(f"{r['path']} is not present in this checkout")
            return {"contents": [{"uri": uri, "mimeType": r["mimeType"],
                                  "text": f.read_text(encoding="utf-8")}]}
    raise ValueError(f"unknown resource {uri!r}")


def list_resources() -> dict:
    out = [{"uri": "dreamon://contract",
            "name": "Result contract and guarantees",
            "description": "What a DREAMON result promises, and which modules are built.",
            "mimeType": "application/json"}]
    for r in STATIC_RESOURCES:
        if (ROOT / r["path"]).is_file():
            out.append({k: r[k] for k in ("uri", "name", "description", "mimeType")})
    for run in dreamon.STORE.list()[-20:]:
        out.append({
            "uri": f"dreamon://runs/{run['run_id']}",
            "name": f"Run {run['run_id']}",
            "description": f"Immutable {run.get('feature')} result, seed {run.get('seed')}.",
            "mimeType": "application/json",
        })
    return {"resources": out}


# --------------------------------------------------------------------------
# JSON-RPC 2.0 over stdio
# --------------------------------------------------------------------------

def _public_tools() -> list:
    return [{k: t[k] for k in ("name", "title", "description", "inputSchema")} for t in TOOLS]


def handle(req: dict):
    method = req.get("method")
    rid = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": (
                "DREAMON computes conservation-genomics and habitat results deterministically. "
                "Call a tool rather than estimating: you cannot produce these figures yourself. "
                "Every result carries citations, scientific checks with their evidence, and "
                "limitations - quote the limitations when you report the figures. Values given "
                "as 'unknown' are genuinely unmeasured and must never be reported as zero. To "
                "couple the models, pass the carrying capacity from simulate_habitat_warming "
                "into optimize_population_rescue, or call run_coupled_rescue_pipeline."
            ),
        }
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": _public_tools()}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            return call_tool(name, args)
        except ValueError as e:
            return {"content": [{"type": "text", "text": f"Input rejected: {e}"}],
                    "isError": True}
        except Exception as e:
            traceback.print_exc(file=sys.stderr)
            return {"content": [{"type": "text",
                                 "text": f"{type(e).__name__} while running {name}: {e}"}],
                    "isError": True}
    if method == "resources/list":
        return list_resources()
    if method == "resources/read":
        try:
            return read_resource(params.get("uri", ""))
        except ValueError as e:
            raise _RpcError(-32602, str(e))
    if rid is None:
        return None
    raise _RpcError(-32601, f"method not found: {method}")


class _RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def serve(stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            _write(stdout, {"jsonrpc": "2.0", "id": None,
                            "error": {"code": -32700, "message": "parse error"}})
            continue

        rid = req.get("id")
        try:
            result = handle(req)
        except _RpcError as e:
            _write(stdout, {"jsonrpc": "2.0", "id": rid,
                            "error": {"code": e.code, "message": e.message}})
            continue
        except Exception as e:  # never take the server down on one bad call
            traceback.print_exc(file=sys.stderr)
            _write(stdout, {"jsonrpc": "2.0", "id": rid,
                            "error": {"code": -32603, "message": f"{type(e).__name__}: {e}"}})
            continue

        if result is None or rid is None:
            continue  # a notification takes no reply
        _write(stdout, {"jsonrpc": "2.0", "id": rid, "result": result})


def _write(stdout, obj):
    stdout.write(json.dumps(obj) + "\n")
    stdout.flush()


if __name__ == "__main__":
    print(f"{SERVER_NAME} MCP server {SERVER_VERSION} on stdio "
          f"({len(TOOLS)} tools)", file=sys.stderr)
    serve()
