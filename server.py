"""
DREAMON application server. Python standard library only.

Run:  python server.py        (then open http://127.0.0.1:8765)

Serves the shell, dispatches feature runs, stores immutable results, exports
them, and answers questions strictly from a selected run's measured facts.
No network calls. No API key. Loopback only.
"""
import gzip
import json
import os
import re
import sys
import importlib
import mimetypes
import tempfile
import traceback
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, unquote, parse_qs

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.envelope import (  # noqa: E402
    DEFAULT_SEED, SCHEMA_REQUEST, SCHEMA_RESULT, Timer, error, wrap, digest,
)
from features.inspector.species_adapter import load_species_catalogue  # noqa: E402
from features.inspector.feature import inspect_and_simulate  # noqa: E402
from features.inspector.copilot import ask_copilot, SUGGESTED_QUESTIONS  # noqa: E402
from features.inspector.evidence import search_europe_pmc  # noqa: E402
from shared.narrate import narrate, lab_guide, LAB_GUIDE  # noqa: E402
from shared.provenance import figure_ids, narrate as narrate_trail, trail  # noqa: E402

HOST = "127.0.0.1"
PORT = int(os.environ.get("DREAMON_PORT", "8765"))
# Where saved runs are written. A serverless host mounts the deployment read
# only and gives you /tmp, so the directory is configurable and the store below
# degrades to memory rather than refusing to start.
def _default_runs_dir() -> Path:
    override = (os.environ.get("DREAMON_RUNS_DIR") or "").strip()
    if override:
        return Path(override)
    if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
        return Path(tempfile.gettempdir()) / "dreamon-runs"
    return ROOT / ".runs"


RUNS_DIR = _default_runs_dir()
DEMO_BUNDLE = ROOT / "data" / "dashboard-demo.json.gz"


def _is_serverless() -> bool:
    return bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))
MAX_BODY = 8 * 1024 * 1024  # 8 MiB; FASTA uploads are small by policy

FEATURES = {
    "pipeline": {
        "label": "Coupled workbench",
        "blurb": "One click: genomics -> CRISPR -> habitat (+2.5 C) -> population.",
    },
    "genomics": {
        "label": "Comparative genomics",
        "blurb": "Ortholog diff: banded alignment, codon scan, functional vs neutral.",
    },
    "crispr": {
        "label": "CRISPR safety",
        "blurb": "PAM scan, on-target score, genome-wide off-target audit.",
    },
    "population": {
        "label": "Genetic-rescue optimizer",
        "blurb": "12 founders, 50-100 generations, four paired arms.",
    },
    "habitat": {
        "label": "Habitat map",
        "blurb": "Where could wildlife still live, now and under a warmer, drier climate?",
    },
    "weaklinks": {
        "label": "Find weak links",
        "blurb": "The single places holding the habitat network together.",
    },
    "critical_habitat": {
        "label": "Wildlife crossings",
        "blurb": "Test highways, underpasses and overpasses on a habitat grid.",
    },
    "corridors": {
        "label": "Reconnect habitats",
        "blurb": "The cheapest compatible ground to restore so separated patches join up.",
    },
}
DEFAULT_FEATURE = "habitat"

# Static files we are willing to serve, by prefix.
STATIC_PREFIXES = ("web/", "features/", "data/", "real_data/", "field/")
STATIC_SUFFIXES = (".html", ".js", ".css", ".json", ".svg", ".map", ".fasta",
                   ".csv", ".txt", ".webmanifest", ".png")



# Real, publicly sourced datasets offered as one-click presets in the dashboard.
# Each entry names its provenance so the interface can state, on screen, exactly
# what a run was fed - the modules themselves never assume real or synthetic.
PRESETS = {
    "genomics": [
        {"id": "tiger-vs-lion",
         "label": "Amur tiger vs African lion (real, Ensembl TRPV3)",
         "note": "Close relatives. Ensembl ENSPTIG00000019488 vs ENSPLOG00000009747; "
                 "both coding sequences verified 100% against Ensembl's published protein.",
         "fields": {"surrogate_fasta": "real_data/genomics/panthera_tigris_TRPV3_cds.fasta",
                    "target_fasta": "real_data/genomics/panthera_leo_TRPV3_cds.fasta"}},
        {"id": "tiger-vs-cat",
         "label": "Amur tiger vs domestic cat (real, Ensembl TRPV3)",
         "note": "More distant relatives, so expect lower identity than the lion pair. "
                 "ENSPTIG00000019488 vs ENSFCTG00005025000.",
         "fields": {"surrogate_fasta": "real_data/genomics/panthera_tigris_TRPV3_cds.fasta",
                    "target_fasta": "real_data/genomics/felis_catus_TRPV3_cds.fasta"}},
        {"id": "mammoth-vs-elephant",
         "label": "Woolly mammoth vs Asian elephant MC1R (real, NCBI)",
         "note": "Extinct-vs-surrogate pair. NCBI GenBank DQ648859.1 (Mammuthus primigenius "
                 "MC1R haplotype 2, protein ABG37011.1) vs DQ648866.1 (Elephas maximus MC1R, "
                 "protein ABG37018.1); both 954 nt CDS verified 100% against published proteins.",
         "fields": {"surrogate_fasta": "real_data/genomics/elephas_maximus_MC1R_cds.fasta",
                    "target_fasta": "real_data/genomics/mammuthus_primigenius_MC1R_cds.fasta"}},
        {"id": "thylacine-vs-dunnart",
         "label": "Thylacine vs fat-tailed dunnart (real, NCBI, EXTINCT species)",
         "note": "The thylacine has been extinct since 1936, so this is museum "
                 "DNA. Both sequences are mitochondrial cytochrome b (NCBI "
                 "M99452.1 and M99463.1), translated with the vertebrate "
                 "mitochondrial code and verified 100% against the published "
                 "proteins AAB40876.1 and AAB40872.1. Ancient and museum DNA is "
                 "overwhelmingly mitochondrial, because a cell carries hundreds "
                 "of copies of that genome and only two of the nuclear one.",
         "fields": {"surrogate_fasta": "real_data/genomics/sminthopsis_crassicaudata_CYTB_cds.fasta",
                    "target_fasta": "real_data/genomics/thylacinus_cynocephalus_CYTB_cds.fasta"}},
        {"id": "planted-truth",
         "label": "Synthetic pair with planted truth (accuracy test)",
         "note": "SYNTHETIC. 12 protein-changing and 36 silent differences were planted here "
                 "on purpose, so recovery can be scored against a known answer.",
         "fields": {}},
    ],
    "crispr": [
        {"id": "cat-locus",
         "label": "Domestic cat TRPV3 locus, 34,454 bp (real, Ensembl)",
         "note": "Real genomic span chrE1:13553687-13588140 of F.catus_Fca126_mat1.0.",
         "fields": {"genome_fasta": "real_data/crispr/felis_catus_TRPV3_locus.fasta"}},
        {"id": "lion-locus",
         "label": "African lion TRPV3 locus, 30,419 bp (real, Ensembl)",
         "note": "Real genomic span chrE2:34958092-34988510 of PanLeo1.0.",
         "fields": {"genome_fasta": "real_data/crispr/panthera_leo_TRPV3_locus.fasta"}},
        {"id": "planted-offtargets",
         "label": "Synthetic genome with planted off-targets (accuracy test)",
         "note": "SYNTHETIC. 11 off-target sites were planted across 2 decoy guides so the "
                 "audit can be scored against a known answer.",
         "fields": {}},
    ],
}

def load_feature(fid):
    mod = importlib.import_module(f"features.{fid}.feature")
    importlib.reload(mod)  # pick up edits without restarting the server
    if not hasattr(mod, "run"):
        raise ValueError(f"features/{fid}/feature.py has no run(payload) function")
    return mod


# ---------------------------------------------------------------- run store
class RunStore:
    """Saved runs are immutable: once written, never mutated."""

    def __init__(self):
        self._mem = {}
        self._order = []
        # Persistence is a convenience, not a requirement. If the filesystem is
        # read only - as it is on a serverless host - the store keeps runs in
        # memory for the life of the process and says so, rather than taking
        # the whole server down at import time.
        self.persistent = True
        try:
            RUNS_DIR.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.persistent = False
            return
        for f in sorted(RUNS_DIR.glob("*.json")):
            try:
                r = json.loads(f.read_text(encoding="utf-8"))
                self._mem[r["run_id"]] = r
                self._order.append(r["run_id"])
            except Exception:
                pass
        # On a serverless host the baseline has to be loaded here, because the
        # platform does not reliably import api/index.py as the module that
        # serves a request - the same trap that once left RUNS_DIR pointing at
        # a read-only directory. Locally a fresh store stays empty, which is
        # what the hosted-history test asserts and what a developer expects.
        if _is_serverless():
            self.load_demo()

    def load_demo(self, path=None):
        """Keep the hosted baseline behind newer runs without writing it to /tmp.

        Called from __init__ as well as from the serverless entry point. The
        entry point alone is not enough: the host does not reliably import
        api/index.py as the module that serves a request, which is the same
        trap that once left RUNS_DIR pointing at a read-only directory. Doing
        it here means the baseline is present whichever module is loaded.
        """
        path = Path(path) if path else DEMO_BUNDLE
        if not path.is_file():
            return 0
        try:
            with gzip.open(path, "rt", encoding="utf-8") as source:
                runs = json.load(source)
        except (OSError, ValueError):
            # A missing or unreadable baseline is not worth failing a request
            # over - the dashboard simply opens empty, as it did before.
            return 0
        if not isinstance(runs, list):
            return 0
        added = []
        for run in runs:
            if not isinstance(run, dict):
                continue
            rid = run.get("run_id")
            if rid and rid not in self._mem:
                self._mem[rid] = run
                added.append(rid)
        self._order[:0] = added
        return len(added)

    def save(self, result):
        rid = result["run_id"]
        if rid in self._mem:
            return self._mem[rid]
        self._mem[rid] = result
        self._order.append(rid)
        if self.persistent:
            try:
                (RUNS_DIR / f"{rid}.json").write_text(
                    json.dumps(result, indent=2), encoding="utf-8"
                )
            except OSError:
                # Lost the disk mid-session; keep serving from memory.
                self.persistent = False
        return result

    def get(self, rid):
        return self._mem.get(rid)

    def list(self):
        out = []
        for rid in reversed(self._order):
            r = self._mem[rid]
            out.append({
                "run_id": rid, "feature": r["feature"], "title": r["title"],
                "headline": r["headline"], "seed": r["seed"],
                "started_utc": r["started_utc"], "duration_ms": r["duration_ms"],
                "inputs_digest": r["inputs_digest"],
                **({"demo": True} if r.get("demo") else {}),
            })
        return out


STORE = RunStore()


# ------------------------------------------------------- deterministic Q&A
STOPWORDS = set("""a an the is are was were be been being do does did of for to in on at by
with from this that these those it its as and or but if then than what which who whom how
why when where show tell me my our your please can could would should i you we""".split())


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9.%+]+", str(text).lower()) if w not in STOPWORDS]


def build_facts(run):
    """Flatten a run into quotable facts, each carrying its citation IDs."""
    facts = []
    # The headline is the single most useful sentence a run produces, and it
    # was not searchable at all - so the most natural question anybody asks,
    # "what did this find", matched nothing.
    if run.get("headline"):
        facts.append({"kind": "finding", "id": "FINDING",
                      "text": run["headline"], "cites": []})
    if run.get("title"):
        facts.append({"kind": "finding", "id": "TITLE",
                      "text": f"This run is a {run['title']}.", "cites": []})
    for m in run.get("metrics", []):
        unit = f" {m['unit']}" if m.get("unit") else ""
        txt = f"{m['label']}: {m['value']}{unit}."
        if m.get("note"):
            txt += f" ({m['note']})"
        facts.append({"kind": "metric", "id": m["id"], "text": txt,
                      "cites": list(m.get("cites") or [])})
    for t in run.get("tables", []):
        for row in t.get("rows", []):
            cells = " | ".join(str(c) for c in row)
            facts.append({"kind": "table-row", "id": t["id"], "text": f"{t['label']} - {cells}",
                          "cites": []})
    for c in run.get("citations", []):
        facts.append({"kind": "source", "id": c["id"],
                      "text": f"{c['label']}: {c['value']}. {c.get('detail','')}".strip(),
                      "cites": [c["id"]]})
    for i, a in enumerate(run.get("assumptions", []), 1):
        facts.append({"kind": "assumption", "id": f"ASSUMPTION-{i}", "text": a, "cites": []})
    for i, l in enumerate(run.get("limitations", []), 1):
        facts.append({"kind": "limitation", "id": f"LIMITATION-{i}", "text": l, "cites": []})
    for gte in run.get("gates", []):
        facts.append({"kind": "gate", "id": gte["id"],
                      "text": f"Gate '{gte['id']}' is {gte['state'].upper()}: {gte['reason']}",
                      "cites": []})
    facts.append({"kind": "provenance", "id": "RUN",
                  "text": (f"Run {run['run_id']} on feature '{run['feature']}' with seed "
                           f"{run['seed']} at {run['started_utc']}, {run['duration_ms']} ms, "
                           f"engine {run['engine']}, inputs digest {run['inputs_digest']}."),
                  "cites": []})
    return facts


# Ordinary ways of asking, mapped to the kind of fact that answers them.
# Pure keyword overlap cannot do this: "what did this find" shares no word with
# any fact, and "is this real data" matched a limitation about habitat loss
# being gradual, because both contain "real".
INTENTS = [
    (("find", "found", "result", "results", "outcome", "conclusion", "summary",
      "summarise", "summarize", "happened", "say", "says", "showing", "shows"),
     ("finding",)),
    (("not", "claim", "claims", "caveat", "caveats", "limitation", "limitations",
      "weakness", "weaknesses", "wrong", "trust", "careful"),
     ("limitation",)),
    (("assume", "assumed", "assumption", "assumptions", "assuming"),
     ("assumption",)),
    (("real", "synthetic", "fake", "genuine", "source", "sources", "provenance",
      "where", "data", "dataset", "came", "download", "downloaded"),
     ("source", "provenance", "limitation")),
    (("reliable", "reliability", "confident", "confidence", "proof", "proven",
      "verified", "check", "checks", "gate", "gates", "valid", "validated"),
     ("gate", "finding")),
    (("reproduce", "reproducible", "seed", "digest", "rerun", "again", "same"),
     ("provenance",)),
    (("fast", "slow", "speed", "time", "took", "duration", "performance"),
     ("provenance", "metric")),
]


def _intent_kinds(qtokens):
    """Which fact kinds this phrasing reaches for, best first.

    Order matters: a question about reliability wants the scientific gate
    before it wants the headline, so the weight falls off along the tuple.
    """
    weights = {}
    for words, ks in INTENTS:
        if qtokens & set(words):
            for rank, kind in enumerate(ks):
                weights[kind] = max(weights.get(kind, 0.0), 1.0 - 0.3 * rank)
    return weights


def answer(run, question):
    """Deterministic local retrieval. Quoted measured facts only. No model, no key."""
    q = set(tokens(question))
    if not q:
        return {"answer": "Ask about a number, a source, an assumption or a gate in this run.",
                "facts": [], "question": question, "run_id": run["run_id"], "method": "local-retrieval"}

    wanted = _intent_kinds(q)
    all_facts = build_facts(run)
    scored = []
    for f in all_facts:
        ft = tokens(f["text"]) + tokens(f["id"])
        if not ft:
            continue
        overlap = q & set(ft)
        intent_weight = wanted.get(f["kind"], 0.0)
        if not overlap and not intent_weight:
            continue
        # favour facts that cover more of the question, shorter facts break ties
        score = len(overlap) / len(q) + 0.15 * len(overlap) - 0.0005 * len(f["text"])
        # A fact of the kind the question reaches for outranks one that merely
        # shares a word with it.
        score += 1.2 * intent_weight
        if f["id"] == "FINDING":
            score += 0.3          # the headline is the answer more often than not
        elif f["id"] == "TITLE":
            score -= 1.5          # knowing which module ran is almost never the answer
        scored.append((score, f))

    scored.sort(key=lambda p: (-p[0], p[1]["id"]))
    top = [f for _, f in scored[:6]]

    if not top:
        # Deliberately returns no facts. Showing the headline here would be
        # worse than showing nothing: a reader who asked something this run
        # cannot answer - "how many tigers are left in India" - would see a
        # measured figure underneath their question and read it as the answer.
        # Saying plainly what can be asked instead is the honest help.
        return {
            "answer": ("Nothing in this run answers that. It was not computed, rather "
                       "than withheld - this answers only from what this run measured, "
                       "and never from outside it. Try asking what it found, what it "
                       "does not claim, what it assumed, whether the data is real, or "
                       "how to reproduce it."),
            "facts": [], "question": question, "run_id": run["run_id"],
            "method": "local-retrieval",
            "suggestions": ["What did this find?", "What does this not claim?",
                            "What did it assume?", "Is this real data or synthetic?",
                            "Can I reproduce it?"],
            "notice": ("Deterministic keyword retrieval over this run's stored facts. "
                       "No language model, no key, no inference."),
        }
    return {
        "answer": "Answering only from run " + run["run_id"] + ". Matching measured facts:",
        "facts": top, "question": question, "run_id": run["run_id"],
        "method": "local-retrieval",
        "notice": ("Deterministic keyword retrieval over this run's stored facts. "
                   "No language model, no key, no inference. "
                   "A chatbot cannot supply scientific results."),
    }


# ------------------------------------------------------------------ handler
class Handler(BaseHTTPRequestHandler):
    server_version = "DREAMON/0.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("  %s %s\n" % (self.address_string(), fmt % args))

    # -- helpers
    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, indent=2).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _fail(self, code, ecode, message, field=None):
        self._send(code, error(ecode, message, field))

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            raise ValueError("empty request body")
        if length > MAX_BODY:
            raise ValueError(f"request body too large ({length} bytes, limit {MAX_BODY})")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(f"request body is not valid UTF-8 JSON: {e}")

    # -- GET
    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/":
            return self._file("web/landing.html")
        if path in ("/dashboard", "/dashboard/"):
            return self._file("web/index.html")
        if path == "/api/species":
            return self._send(200, load_species_catalogue())
        if path == "/api/benchmarks":
            return self._send(200, json.loads((ROOT / "benchmark_results.json").read_text(encoding="utf-8")))
        if path == "/api/evidence":
            qs = parse_qs(parsed.query)
            q = (qs.get("query") or [""])[0]
            limit = (qs.get("limit") or ["5"])[0]
            try:
                return self._send(200, search_europe_pmc(q, int(limit)))
            except ValueError as e:
                return self._fail(400, "invalid_input", str(e))
        if path == "/api/copilot/questions":
            return self._send(200, {"questions": SUGGESTED_QUESTIONS})
        if path == "/api/presets":
            return self._send(200, {"presets": PRESETS})
        if path == "/mcp":
            from mcp_server import (PROTOCOL_VERSION, SERVER_NAME, SERVER_VERSION,
                                    _public_tools, list_resources)
            return self._send(200, {
                "server": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "protocolVersion": PROTOCOL_VERSION,
                "transport": "Streamable HTTP - POST JSON-RPC 2.0 to this same URL",
                "note": ("This endpoint is the remote transport for the DREAMON MCP server. "
                         "GET describes it; POST speaks the protocol. For a conservation "
                         "department the stdio transport (python mcp_server.py) is the one to "
                         "deploy, because it keeps sensitive data on the department's own "
                         "machine and is not reachable from the internet."),
                "tools": [{"name": t["name"], "title": t["title"]} for t in _public_tools()],
                "resources": [r["uri"] for r in list_resources()["resources"]
                              if not r["uri"].startswith("dreamon://runs/")],
                "docs": "/docs/MCP_SERVER.md",
            })
        if path.startswith("/api/provenance/"):
            rest = path[len("/api/provenance/"):].strip("/")
            parts = rest.split("/", 1)
            run = STORE.get(parts[0]) if parts and parts[0] else None
            if not run:
                return self._fail(404, "no_such_run",
                                  f"no saved run {parts[0]!r}" if parts else
                                  "give a run id and a figure id")
            if len(parts) < 2 or not parts[1]:
                # Listing what CAN be asked for is more useful than an error.
                return self._send(200, {"run_id": run["run_id"],
                                        "feature": run.get("feature"),
                                        "figures": figure_ids(run)})
            try:
                t = trail(run, parts[1])
            except ValueError as e:
                return self._fail(404, "no_such_figure", str(e))
            t["plain_english"] = narrate_trail(t)
            return self._send(200, t)
        # Two doors, no authentication. /start offers the choice; /field is
        # the phone view. The dashboard keeps "/" so nothing that links to it
        # breaks, and nothing under web/ had to change.
        if path in ("/start", "/start/"):
            return self._file("field/start.html")
        if path in ("/field", "/field/"):
            return self._file("field/index.html")
        if path == "/api/labguide":
            return self._send(200, {"labs": LAB_GUIDE})
        if path == "/api/features":
            return self._send(200, {"features": [
                {"id": k, **v, "panel": f"/features/{k}/panel.js",
                 "built": (ROOT / "features" / k / "feature.py").exists()}
                for k, v in FEATURES.items()
            ], "default_seed": DEFAULT_SEED, "default_feature": DEFAULT_FEATURE,
               "contract": "v2"})
        if path == "/api/runs":
            return self._send(200, {"runs": STORE.list()})
        if path.startswith("/api/runs/"):
            r = STORE.get(path[len("/api/runs/"):])
            return self._send(200, r) if r else self._fail(404, "no_such_run", "unknown run_id")
        if path.startswith("/api/export/"):
            rid = path[len("/api/export/"):].removesuffix(".json")
            r = STORE.get(rid)
            if not r:
                return self._fail(404, "no_such_run", "unknown run_id")
            return self._send(200, r, extra={
                "Content-Disposition": f'attachment; filename="{rid}.json"'})
        return self._file(path.lstrip("/"))

    def _file(self, rel):
        rel = rel.replace("\\", "/")
        if not rel.startswith(STATIC_PREFIXES) or not rel.endswith(STATIC_SUFFIXES):
            return self._fail(404, "not_found", f"not served: {rel}")
        target = (ROOT / rel).resolve()
        if ROOT not in target.parents or not target.is_file():
            return self._fail(404, "not_found", f"no such file: {rel}")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix == ".js":
            ctype = "text/javascript"
        elif target.suffix == ".webmanifest":
            # Browsers refuse a manifest served as anything else.
            ctype = "application/manifest+json"
        self._send(200, target.read_bytes(), f"{ctype}; charset=utf-8")

    # -- POST
    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        try:
            body = self._read_json()
        except ValueError as e:
            return self._fail(400, "bad_request", str(e))

        if path == "/api/run":
            return self._run(body)
        if path == "/api/inspect":
            try:
                return self._send(200, inspect_and_simulate(body))
            except ValueError as e:
                return self._fail(400, "invalid_input", str(e))
        if path == "/api/copilot":
            try:
                ctx = body.get("assessment_context") or body.get("context") or {}
                q = body.get("question", "")
                arts = body.get("evidence_articles") or []
                return self._send(200, ask_copilot(ctx, q, arts))
            except ValueError as e:
                return self._fail(400, "invalid_input", str(e))
        if path == "/mcp":
            # The same handle() the stdio transport uses, so the two transports
            # cannot answer differently. Imported lazily because mcp_server
            # imports this module for the registry and run store.
            from mcp_server import handle, _RpcError
            rid = body.get("id")
            try:
                result = handle(body)
            except _RpcError as e:
                return self._send(200, {"jsonrpc": "2.0", "id": rid,
                                        "error": {"code": e.code, "message": e.message}})
            except Exception as e:
                traceback.print_exc()
                return self._send(200, {"jsonrpc": "2.0", "id": rid,
                                        "error": {"code": -32603,
                                                  "message": f"{type(e).__name__}: {e}"}})
            if result is None or rid is None:
                return self._send(202, {"ok": True})
            return self._send(200, {"jsonrpc": "2.0", "id": rid, "result": result})
        if path == "/api/explain":
            rid = body.get("run_id")
            run = STORE.get(rid) if rid else body.get("result")
            if not isinstance(run, dict) or run.get("schema") != SCHEMA_RESULT:
                return self._fail(404, "no_such_run",
                                  "pass a saved run_id, or the result envelope itself")
            offline = bool(body.get("offline"))
            from shared.narrate import deterministic_briefing
            out = deterministic_briefing(run) if offline else narrate(run)
            out["run_id"] = run.get("run_id")
            out["feature"] = run.get("feature")
            return self._send(200, out)
        if path == "/api/ask":
            rid = body.get("run_id")
            run = STORE.get(rid)
            if not run:
                return self._fail(404, "no_such_run",
                                  "select a saved run before asking a question")
            return self._send(200, answer(run, body.get("question", "")))
        return self._fail(404, "not_found", f"no such endpoint: {path}")

    def _run(self, body):
        if body.get("schema") not in (None, SCHEMA_REQUEST):
            return self._fail(400, "bad_schema",
                              f"expected {SCHEMA_REQUEST}, got {body.get('schema')!r}", "schema")
        fid = body.get("feature")
        if fid not in FEATURES:
            return self._fail(400, "unknown_feature",
                              f"feature must be one of {sorted(FEATURES)}", "feature")
        payload = body.get("payload")
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            return self._fail(400, "bad_payload", "payload must be an object", "payload")

        try:
            seed = int(body.get("seed", DEFAULT_SEED))
        except (TypeError, ValueError):
            return self._fail(400, "bad_seed", "seed must be an integer", "seed")

        payload = dict(payload)
        payload["seed"] = seed

        try:
            mod = load_feature(fid)
        except ModuleNotFoundError:
            return self._fail(501, "feature_not_built",
                              f"features/{fid}/feature.py does not exist yet", "feature")
        except ValueError as e:
            return self._fail(501, "feature_incomplete", str(e), "feature")

        try:
            with Timer() as t:
                out = mod.run(payload)
        except ValueError as e:
            return self._fail(400, "invalid_input", str(e))
        except Exception as e:
            traceback.print_exc()
            return self._fail(500, "feature_error",
                              f"{type(e).__name__} in features/{fid}/feature.py: {e}")

        if not isinstance(out, dict):
            return self._fail(500, "bad_feature_output",
                              f"features/{fid}/feature.py run() returned {type(out).__name__}, "
                              "expected dict")
        if not out.get("citations"):
            return self._fail(500, "uncited_result",
                              f"features/{fid} returned a result with no citations; "
                              "the contract requires at least one")

        return self._send(200, STORE.save(wrap(fid, seed, payload, out, t.ms)))


def main():
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    built = [f for f in FEATURES if (ROOT / "features" / f / "feature.py").exists()]
    print(f"DREAMON prototype on http://{HOST}:{PORT}")
    print(f"  features built: {', '.join(built) or 'none'}")
    print(f"  saved runs:     {len(STORE.list())} in {RUNS_DIR}")
    print("  Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
        srv.server_close()


if __name__ == "__main__":
    main()
