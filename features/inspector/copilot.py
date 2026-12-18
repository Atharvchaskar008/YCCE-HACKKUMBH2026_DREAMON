"""Module 2: DREAMON Scientific Copilot (Server-side Gemini + Deterministic Fallback).

Privacy rule: NEVER transmit raw genomic sequences to external AI providers.
Honesty rule: NEVER fabricate publications, citations, or clinical/editing instructions.
"""
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

SUGGESTED_QUESTIONS = [
    "Explain this simulation.",
    "What are the documented concerns?",
    "What information is missing?",
    "How reliable is the available evidence?",
    "Summarise this assessment.",
]

SCIENTIFIC_DISCLAIMER = (
    "Scientific Disclaimer: DREAMON provides exploratory sequence inspection and illustrative "
    "synthetic simulations for conservation decision-support only. It does NOT provide "
    "experimentally validated genetic risk predictions, clinical diagnoses, or actionable "
    "genetic editing instructions."
)

FORBIDDEN_SEQUENCE_KEYS = {
    "sequence", "raw_sequence", "fasta_text", "surrogate_fasta", "target_fasta",
    "genome_fasta", "viewer_sequence", "dna", "bases",
}
LONG_DNA_RE = re.compile(r"[ACGTUNRYWSMKBDHVacgtunrywsmkbdhv]{30,}")


def _load_env_key() -> tuple[str | None, str]:
    """Read Gemini API key strictly server-side from environment or local .env file."""
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = (os.environ.get(var) or "").strip()
        if val:
            return val, var

    env_file = ROOT / ".env"
    if env_file.is_file():
        try:
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k in ("GEMINI_API_KEY", "GOOGLE_API_KEY") and v:
                    return v, f".env:{k}"
        except OSError:
            pass
    return None, "none"


def sanitize_context_for_ai(context: dict, evidence_articles: list | None = None) -> dict:
    """Strip any raw DNA sequence fields or long nucleotide strings before AI transmission."""

    def _scrub(obj):
        if isinstance(obj, dict):
            cleaned = {}
            for k, v in obj.items():
                if str(k).lower() in FORBIDDEN_SEQUENCE_KEYS:
                    continue
                cleaned[k] = _scrub(v)
            return cleaned
        if isinstance(obj, list):
            return [_scrub(x) for x in obj]
        if isinstance(obj, str):
            return LONG_DNA_RE.sub("[SEQUENCE_REDACTED]", obj)
        return obj

    safe_ctx = _scrub(context or {})
    refs = []
    for art in (evidence_articles or [])[:5]:
        if isinstance(art, dict) and art.get("title") and art.get("source_url"):
            refs.append({
                "title": str(art["title"]),
                "authors": str(art.get("authors") or "Unknown authors"),
                "year": str(art.get("year") or "unknown"),
                "source_url": str(art["source_url"]),
            })
    safe_ctx["verified_europe_pmc_references"] = refs
    return safe_ctx


def _normalize_structured_reply(raw: dict, refs: list, mode: str, mode_label: str, reason: str = "") -> dict:
    def _as_list(val):
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str) and val.strip():
            return [val.strip()]
        return []

    return {
        "mode": mode,
        "mode_label": mode_label,
        "fallback_reason": reason,
        "privacy_verified": True,
        "assessment_summary": str(raw.get("assessment_summary") or "").strip(),
        "documented_concerns": _as_list(raw.get("documented_concerns")),
        "research_limitations": _as_list(raw.get("research_limitations")),
        "evidence_gaps": _as_list(raw.get("evidence_gaps")),
        "scientific_references": refs,
        "scientific_disclaimer": str(raw.get("scientific_disclaimer") or SCIENTIFIC_DISCLAIMER),
    }


def deterministic_copilot_reply(context: dict, question: str, evidence_articles: list | None = None, reason: str = "") -> dict:
    """Clearly labelled deterministic explanation computed solely from assessment_context."""
    safe = sanitize_context_for_ai(context, evidence_articles)
    sp = safe.get("species") or {}
    ds = safe.get("dataset_statistics") or {}
    val = safe.get("validation_results") or {}
    sim = safe.get("illustrative_simulation") or {}
    sim_sum = sim.get("summary") or {}
    unc = sim.get("research_uncertainty") or {}

    sp_name = sp.get("common_name") or "Selected species"
    seq_len = ds.get("sequence_length", "unknown")
    counts = ds.get("counts") or {}
    ambig_n = counts.get("ambiguous_total", 0)
    warnings = val.get("warnings") or []

    b_he50 = sim_sum.get("before_he_gen50", "unknown")
    a_he50 = sim_sum.get("after_he_gen50", "unknown")

    q_lower = (question or "").lower()

    if safe.get("measurements_only"):
        summary = (f"The file contains {seq_len} DNA letters. The number of unclear letters is {ambig_n}. "
                   "These counts cannot identify the species or predict survival.")
        if "concern" in q_lower or "quality" in q_lower:
            summary = warnings[0] if warnings else "The file passed the sequence format checks. Its origin is unverified."
        elif "missing" in q_lower or "survival" in q_lower or "simulation" in q_lower:
            summary = "Survival estimates need population and habitat data. A DNA file alone cannot provide them."
        return _normalize_structured_reply(
            {"assessment_summary": summary, "documented_concerns": warnings,
             "research_limitations": safe.get("documented_limitations", []),
             "evidence_gaps": ["The file's origin has not been independently verified."]},
            refs=safe.get("verified_europe_pmc_references", []), mode="measured", mode_label="File measurements")
    if "explain" in q_lower or "simulation" in q_lower:
        summary = (
            f"After 50 generations, genetic diversity scored {b_he50} without rescue and {a_he50} "
            "with rescue. This is a simulated example. It cannot predict survival."
        )
    elif "concern" in q_lower:
        summary = (
            f"The catalogue lists {len(sp.get('documented_concerns') or [])} concerns for {sp_name}. "
            f"The file check raised {len(warnings)} warnings."
        )
    elif "missing" in q_lower or "gap" in q_lower:
        summary = (
            f"The file contains {seq_len} DNA letters. It cannot tell us how the animals are related "
            "or whether a rescue would work in the wild."
        )
    elif "reliab" in q_lower or "evidence" in q_lower or "uncertain" in q_lower:
        summary = (
            f"We counted {seq_len} letters in the file. The population graph uses simulated data. "
            f"Overall uncertainty is rated {unc.get('overall_uncertainty', 'unknown')}."
        )
    else:
        summary = (
            f"The file contains {seq_len} DNA letters. The number of unclear letters is {ambig_n}. "
            "The population results are examples only."
        )

    concerns = list(sp.get("documented_concerns") or [])
    if warnings:
        concerns.extend([f"Dataset validation warning: {w}" for w in warnings])
    if not concerns:
        concerns.append("No sequence-specific validation warnings raised, though locus scope remains limited.")

    limitations = list(safe.get("documented_limitations") or [])
    if not limitations:
        limitations.append("Illustrative synthetic curves do not constitute experimentally validated genetic risk.")

    gaps = list(sp.get("evidence_gaps") or [])
    gaps.extend(unc.get("factors") or [])
    if not safe.get("verified_europe_pmc_references"):
        gaps.append("No live Europe PMC publications are attached in this offline/current session context.")

    refs = safe.get("verified_europe_pmc_references") or []
    return _normalize_structured_reply(
        {
            "assessment_summary": summary,
            "documented_concerns": concerns,
            "research_limitations": limitations,
            "evidence_gaps": gaps,
            "scientific_disclaimer": SCIENTIFIC_DISCLAIMER,
        },
        refs=refs,
        mode="deterministic-fallback",
        mode_label="Offline summary",
        reason=reason or "No server-side GEMINI_API_KEY configured; generated deterministically from calculated statistics.",
    )


def ask_copilot(context: dict, question: str, evidence_articles: list | None = None) -> dict:
    """Answer a Scientific Copilot question using Gemini server-side or deterministic fallback."""
    if not isinstance(context, dict) or not context.get("dataset_statistics"):
        raise ValueError("Run DNA inspection & simulation first so assessment_context is populated.")

    q = str(question or "").strip() or "Summarise this assessment."
    if context.get("measurements_only"):
        return deterministic_copilot_reply(context, q, evidence_articles)
    safe_ctx = sanitize_context_for_ai(context, evidence_articles)
    refs = safe_ctx.get("verified_europe_pmc_references") or []

    api_key, key_source = _load_env_key()
    if not api_key:
        return deterministic_copilot_reply(
            safe_ctx, q, refs,
            reason="GEMINI_API_KEY / GOOGLE_API_KEY not configured on server; using deterministic offline analysis.",
        )

    model = os.environ.get("DREAMON_GEMINI_MODEL", "gemini-2.5-flash")
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    system_prompt = (
        "You are the DREAMON Scientific Copilot for conservation genomics decision-support. "
        "Strict rules: "
        "1) Answer ONLY from the provided structured assessment_context JSON. "
        "2) Distinguish real calculated sequence statistics from illustrative synthetic simulation numbers. "
        "3) NEVER invent citations, DOIs, or biological measurements not in the JSON. "
        "4) NEVER claim experimentally validated genetic risk prediction or generate actionable CRISPR/genetic editing instructions. "
        "5) Return valid JSON with keys: assessment_summary (one or two plain sentences under 40 words for a beginner), documented_concerns (string[]), "
        "research_limitations (string[]), evidence_gaps (string[]), scientific_disclaimer (string)."
    )

    body = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{
            "role": "user",
            "parts": [{
                "text": (
                    f"Question: {q}\n\n"
                    f"Structured Assessment Context (raw DNA sequence deliberately omitted):\n"
                    f"{json.dumps(safe_ctx, indent=2)}"
                )
            }],
        }],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        if not isinstance(parsed, dict) or not 1 <= len(str(parsed.get("assessment_summary") or "").split()) <= 40:
            return deterministic_copilot_reply(safe_ctx, q, refs, reason="Used the short offline summary.")
        return _normalize_structured_reply(
            parsed,
            refs=refs,
            mode="gemini-api",
            mode_label=f"Gemini API ({model}, server-side {key_source})",
            reason="",
        )
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, ValueError, TimeoutError) as exc:
        return deterministic_copilot_reply(
            safe_ctx, q, refs,
            reason=f"Gemini API unavailable ({type(exc).__name__}); using deterministic fallback.",
        )
