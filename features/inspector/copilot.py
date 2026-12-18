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
    ev = safe.get("evidence_availability") or {}
    ref_avail = ev.get("reference_data") or sp.get("reference_data_availability") or {}

    sp_name = sp.get("common_name") or "Selected species"
    sci_name = sp.get("scientific_name") or "Unknown taxon"
    seq_len = ds.get("sequence_length", "unknown")
    gc_pct = ds.get("gc_content_pct", "unknown")
    counts = ds.get("counts") or {}
    ambig_n = counts.get("ambiguous_total", 0)
    ambig_pct = (ds.get("percentages") or {}).get("ambiguous", 0)
    q_tier = ds.get("quality_tier", "unknown")
    warnings = val.get("warnings") or []

    b_he0 = sim_sum.get("before_he_gen0", "unknown")
    b_he50 = sim_sum.get("before_he_gen50", "unknown")
    a_he50 = sim_sum.get("after_he_gen50", "unknown")
    d_he = sim_sum.get("illustrative_delta_he", "unknown")
    b_f50 = sim_sum.get("before_inbreeding_f_gen50", "unknown")
    a_f50 = sim_sum.get("after_inbreeding_f_gen50", "unknown")

    q_lower = (question or "").lower()

    if "explain" in q_lower or "simulation" in q_lower:
        summary = (
            f"For {sp_name} ({sci_name}), real sequence inspection measured {seq_len} nt "
            f"({gc_pct}% GC, {ambig_n} ambiguous bases / {ambig_pct}%, quality tier: {q_tier}). "
            f"Separately, the {sim.get('scenario_label', 'illustrative simulation')} shows a predefined "
            f"synthetic baseline declining from He {b_he0} to {b_he50} (inbreeding F={b_f50}) over 50 "
            f"generations versus an illustrative rescue curve reaching He {a_he50} (F={a_f50}, delta +{d_he}). "
            f"These curves are synthetic visual examples, not experimental predictions."
        )
    elif "concern" in q_lower:
        summary = (
            f"Documented conservation and dataset concerns for {sp_name} ({sci_name}, status: "
            f"{sp.get('iucn_status', 'unknown')}) include {len(sp.get('documented_concerns') or [])} "
            f"species-level bottleneck risks and {len(warnings)} sequence validation warning(s) on the "
            f"{seq_len} nt input ({q_tier} quality)."
        )
    elif "missing" in q_lower or "gap" in q_lower:
        summary = (
            f"Key missing information for {sp_name}: reference data availability is rated "
            f"'{ref_avail.get('level', 'Unknown')}', the inspected upload covers only {seq_len} nt "
            f"({ds.get('record_count', 0)} record(s)) rather than a full founder pedigree or whole-genome "
            f"panel, and live empirical validation data is absent."
        )
    elif "reliab" in q_lower or "evidence" in q_lower or "uncertain" in q_lower:
        summary = (
            f"Evidence reliability assessment: overall research uncertainty is '{unc.get('overall_uncertainty', 'Elevated')}'. "
            f"The nucleotide statistics ({seq_len} nt, {gc_pct}% GC, {ambig_n} ambiguous bases) are exact "
            f"calculations on the uploaded input, whereas the before-and-after curves are predefined synthetic "
            f"examples. Reference genome status: '{ref_avail.get('level', 'Unknown')}'."
        )
    else:
        summary = (
            f"Assessment Summary for {sp_name} ({sci_name}): Inspected {seq_len} nt across "
            f"{ds.get('record_count', 0)} FASTA record(s) with {gc_pct}% GC and {ambig_n} ambiguous bases "
            f"(quality: {q_tier}). Illustrative synthetic comparison shows delta He +{d_he} at generation 50 "
            f"under '{unc.get('overall_uncertainty', 'Elevated')}' research uncertainty. "
            f"{len(safe.get('verified_europe_pmc_references') or [])} verified Europe PMC reference(s) attached."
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
        mode_label="Deterministic Fallback (Gemini API unavailable)",
        reason=reason or "No server-side GEMINI_API_KEY configured; generated deterministically from calculated statistics.",
    )


def ask_copilot(context: dict, question: str, evidence_articles: list | None = None) -> dict:
    """Answer a Scientific Copilot question using Gemini server-side or deterministic fallback."""
    if not isinstance(context, dict) or not context.get("dataset_statistics"):
        raise ValueError("Run DNA inspection & simulation first so assessment_context is populated.")

    q = str(question or "").strip() or "Summarise this assessment."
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
        "5) Return valid JSON with keys: assessment_summary (string), documented_concerns (string[]), "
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
