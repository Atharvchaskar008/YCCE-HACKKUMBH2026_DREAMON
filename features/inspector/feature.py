"""Module 1: DREAMON Genomic Data Inspection & Illustrative Simulation Engine.

Separates REAL calculated sequence statistics (FASTA validation, length,
nucleotide composition, GC%, ambiguous IUPAC base detection, sliding-window GC)
from clearly labelled ILLUSTRATIVE SYNTHETIC simulation trajectories.

Never claims experimentally validated genetic risk prediction and never
generates actionable genetic editing instructions.
"""
import hashlib
import math
import random
import re
from pathlib import Path

from features.inspector.species_adapter import get_species, load_species_catalogue

ROOT = Path(__file__).resolve().parent.parent.parent
MAX_FASTA_BYTES = 4 * 1024 * 1024
MAX_VIEWER_NT = 12_000

CANONICAL_BASES = set("ACGTU")
IUPAC_AMBIGUOUS = set("NRYWSMKBDHV")
VALID_DNA_CHARS = CANONICAL_BASES | IUPAC_AMBIGUOUS | set("-")

ILLUSTRATIVE_SCENARIOS = {
    "bottleneck-recovery": {
        "label": "Synthetic Example A: 12-Founder Bottleneck vs. Guided Pairing",
        "description": (
            "Predefined synthetic illustrative curves comparing unguided bottleneck drift "
            "against hypothetical optimal-kinship management over 50 generations."
        ),
        "base_he_start": 0.42,
        "before_decay_rate": 0.018,
        "after_retention_factor": 0.88,
        "before_f_end": 0.56,
        "after_f_end": 0.19,
    },
    "habitat-stress": {
        "label": "Synthetic Example B: Genetic Retention Under +2.5 C Habitat Stress",
        "description": (
            "Predefined synthetic illustrative curves illustrating combined demographic "
            "and thermal carrying-capacity pressure relative to baseline."
        ),
        "base_he_start": 0.40,
        "before_decay_rate": 0.022,
        "after_retention_factor": 0.81,
        "before_f_end": 0.63,
        "after_f_end": 0.25,
    },
}


def parse_iupac_fasta(text: str, input_mode: str = "fasta", max_records: int = 50) -> dict:
    """Validate and parse FASTA (or manual raw/FASTA input) with IUPAC ambiguity support.

    Returns dict with records, validation warnings, and metadata.
    Raises ValueError with clear human-readable diagnostics on invalid input.
    """
    if not text or not str(text).strip():
        raise ValueError("DNA input is empty. Upload a FASTA file or paste a sequence.")

    raw = str(text)
    if len(raw.encode("utf-8")) > MAX_FASTA_BYTES:
        raise ValueError(f"Input exceeds the {MAX_FASTA_BYTES // (1024 * 1024)} MB safety limit.")

    norm = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
    lines = [ln.strip() for ln in norm.split("\n") if ln.strip()]
    if not lines:
        raise ValueError("DNA input contains only whitespace.")

    warnings = []
    has_header = lines[0].startswith(">")

    if input_mode == "fasta" and not has_header:
        raise ValueError(
            "Invalid FASTA format: must begin with a '>' header line (e.g. '>sample_locus')."
        )

    if input_mode == "manual" and not has_header:
        # Allow raw sequence in manual mode, wrapping it transparently as a synthetic header.
        lines = [">manual_input_sequence"] + lines
        warnings.append("Manual sequence lacked a '>' header; treated as single FASTA record.")

    records = []
    cur_header = None
    cur_buf = []

    for ln in lines:
        if ln.startswith(">"):
            if cur_header is not None:
                seq_raw = "".join(cur_buf)
                if not seq_raw:
                    raise ValueError(f"FASTA record '{cur_header}' has a header but no sequence.")
                records.append((cur_header, seq_raw))
            cur_header = ln[1:].strip() or "unnamed_record"
            cur_buf = []
            if len(records) >= max_records:
                raise ValueError(f"More than {max_records} FASTA records; please supply a smaller file.")
        else:
            if cur_header is None:
                raise ValueError("Sequence lines appeared before the first '>' FASTA header.")
            cleaned = re.sub(r"\s+", "", ln).upper()
            cur_buf.append(cleaned)

    if cur_header is not None:
        seq_raw = "".join(cur_buf)
        if not seq_raw:
            raise ValueError(f"FASTA record '{cur_header}' has a header but no sequence.")
        records.append((cur_header, seq_raw))

    if not records:
        raise ValueError("No FASTA records could be parsed.")

    parsed = []
    total_gaps = 0
    total_u = 0

    for header, seq_raw in records:
        bad = sorted(set(seq_raw) - VALID_DNA_CHARS)
        if bad:
            sample_bad = "".join(bad[:12])
            raise ValueError(
                f"Record '{header}' contains invalid non-DNA characters ({sample_bad}). "
                "Accepted characters: A, C, G, T, U, IUPAC ambiguity codes (N,R,Y,W,S,M,K,B,D,H,V), and '-'."
            )
        gaps = seq_raw.count("-")
        u_count = seq_raw.count("U")
        total_gaps += gaps
        total_u += u_count
        seq_clean = seq_raw.replace("-", "")
        if not seq_clean:
            raise ValueError(f"Record '{header}' contains only gap '-' characters.")
        parsed.append({"header": header, "sequence": seq_clean, "gaps_removed": gaps, "u_bases": u_count})

    if total_gaps > 0:
        warnings.append(f"Removed {total_gaps} alignment gap '-' character(s) during normalization.")
    if total_u > 0:
        warnings.append(f"Detected {total_u} uracil 'U' base(s); counted alongside 'T' for nucleotide statistics.")
    if len(parsed) > 1:
        warnings.append(f"Multi-FASTA input ({len(parsed)} records); aggregate statistics combine all records.")

    return {"records": parsed, "warnings": warnings, "format": "FASTA"}


def _extract_header_metadata(header: str) -> dict:
    """Extract lightweight structured metadata tokens from a FASTA header without guessing."""
    tokens = header.split(None, 1)
    primary_id = tokens[0] if tokens else header
    description = tokens[1] if len(tokens) > 1 else ""
    acc_match = re.search(r"\b([A-Z]{1,4}_?\d+(?:\.\d+)?)\b", header)
    return {
        "raw_header": header,
        "primary_id": primary_id,
        "description": description or "none",
        "accession_token": acc_match.group(1) if acc_match else "unknown",
    }


def compute_sequence_statistics(parsed: dict) -> dict:
    """Compute real deterministic nucleotide statistics from parsed FASTA records."""
    records = parsed["records"]
    warnings = list(parsed["warnings"])

    combined = "".join(r["sequence"] for r in records)
    seq_len = len(combined)
    seq_sha256 = hashlib.sha256(combined.encode("utf-8")).hexdigest()

    counts = {
        "A": combined.count("A"),
        "T": combined.count("T") + combined.count("U"),
        "G": combined.count("G"),
        "C": combined.count("C"),
        "N": combined.count("N"),
    }
    other_ambig = {}
    for ch in sorted(IUPAC_AMBIGUOUS - {"N"}):
        cnt = combined.count(ch)
        if cnt:
            other_ambig[ch] = cnt
    other_ambig_total = sum(other_ambig.values())
    ambiguous_total = counts["N"] + other_ambig_total
    atgc_total = counts["A"] + counts["T"] + counts["G"] + counts["C"]

    gc_pct = round(((counts["G"] + counts["C"]) / atgc_total) * 100.0, 3) if atgc_total > 0 else "unknown"
    at_pct = round(((counts["A"] + counts["T"]) / atgc_total) * 100.0, 3) if atgc_total > 0 else "unknown"
    ambig_pct = round((ambiguous_total / seq_len) * 100.0, 3) if seq_len > 0 else 0.0

    # Ambiguous nucleotide positions (1-based on combined sequence, capped at 50 for UI)
    ambig_positions = []
    for idx, ch in enumerate(combined, start=1):
        if ch in IUPAC_AMBIGUOUS:
            ambig_positions.append({"position": idx, "base": ch})
            if len(ambig_positions) >= 50:
                break

    if seq_len < 60:
        warnings.append(f"Short sequence ({seq_len} nt < 60 nt); statistical representativeness is limited.")
    if ambig_pct > 5.0:
        warnings.append(f"Elevated ambiguous base ratio ({ambig_pct:.2f}% > 5.0%); sequence quality degraded.")
    if atgc_total == 0:
        warnings.append("No canonical A/T/G/C nucleotides detected; GC content is 'unknown'.")

    if atgc_total == 0 or seq_len < 30:
        quality_tier = "Insufficient"
    elif ambig_pct > 5.0 or seq_len < 120:
        quality_tier = "Low"
    elif ambig_pct > 1.0 or seq_len < 300:
        quality_tier = "Moderate"
    else:
        quality_tier = "High"

    # Sliding window GC profile for sequence visualization
    win_size = max(10, min(60, seq_len // 8 if seq_len >= 80 else seq_len))
    step = max(5, win_size // 2)
    gc_windows = []
    if seq_len >= 10:
        for start in range(0, max(1, seq_len - win_size + 1), step):
            chunk = combined[start:start + win_size]
            atgc_c = sum(chunk.count(b) for b in ("A", "T", "U", "G", "C"))
            gc_c = chunk.count("G") + chunk.count("C")
            val = round((gc_c / atgc_c) * 100.0, 2) if atgc_c else None
            gc_windows.append([start + 1, val])

    per_record = []
    for r in records:
        s = r["sequence"]
        rlen = len(s)
        r_atgc = s.count("A") + s.count("T") + s.count("U") + s.count("G") + s.count("C")
        r_gc = round(((s.count("G") + s.count("C")) / r_atgc) * 100.0, 2) if r_atgc else "unknown"
        r_ambig = sum(1 for ch in s if ch in IUPAC_AMBIGUOUS)
        meta = _extract_header_metadata(r["header"])
        per_record.append({
            **meta,
            "length": rlen,
            "gc_pct": r_gc,
            "ambiguous_count": r_ambig,
            "gaps_removed": r["gaps_removed"],
        })

    preview_seq = combined[:MAX_VIEWER_NT]
    return {
        "sequence_length": seq_len,
        "record_count": len(records),
        "sequence_sha256": f"sha256:{seq_sha256[:16]}",
        "counts": {
            "A": counts["A"],
            "T": counts["T"],
            "G": counts["G"],
            "C": counts["C"],
            "N": counts["N"],
            "other_ambiguous": other_ambig_total,
            "ambiguous_total": ambiguous_total,
            "canonical_atgc": atgc_total,
        },
        "percentages": {
            "A": round((counts["A"] / seq_len) * 100.0, 2) if seq_len else 0.0,
            "T": round((counts["T"] / seq_len) * 100.0, 2) if seq_len else 0.0,
            "G": round((counts["G"] / seq_len) * 100.0, 2) if seq_len else 0.0,
            "C": round((counts["C"] / seq_len) * 100.0, 2) if seq_len else 0.0,
            "ambiguous": ambig_pct,
        },
        "ambiguous_breakdown": other_ambig,
        "ambiguous_positions_sample": ambig_positions,
        "gc_content_pct": gc_pct,
        "at_content_pct": at_pct,
        "quality_tier": quality_tier,
        "warnings": warnings,
        "records": per_record,
        "gc_windows": gc_windows,
        "gc_window_size": win_size,
        "viewer_sequence": preview_seq,
        "viewer_truncated": seq_len > MAX_VIEWER_NT,
    }


def build_illustrative_simulation(stats: dict, species: dict, scenario_id: str, seed: int) -> dict:
    """Generate a clearly labelled ILLUSTRATIVE SYNTHETIC before-and-after simulation.

    Uses predefined synthetic scenario templates modulated transparently by seed and
    dataset quality indicators. Explicitly distinguished from real sequence metrics.
    """
    scenario = ILLUSTRATIVE_SCENARIOS.get(scenario_id) or ILLUSTRATIVE_SCENARIOS["bottleneck-recovery"]
    rng = random.Random(int(seed))
    founders = species.get("surviving_founders")
    founder_n = int(founders) if isinstance(founders, (int, float)) and founders >= 2 else 12

    # Transparent synthetic parameter offsets (never claimed as biological truth)
    quality_penalty = {"High": 0.0, "Moderate": 0.04, "Low": 0.09, "Insufficient": 0.15}[stats["quality_tier"]]
    he0 = round(scenario["base_he_start"] + rng.uniform(-0.015, 0.015), 4)
    ne_eff = max(2.0, min(20.0, float(founder_n)))

    generations = list(range(0, 51, 5))
    before_he = []
    after_he = []
    for g in generations:
        drift_factor = (1.0 - 1.0 / (2.0 * ne_eff)) ** g
        b_val = max(0.05, round(he0 * drift_factor * math.exp(-scenario["before_decay_rate"] * g / 5.0), 4))
        a_target = min(0.85, he0 + (1.0 - he0) * 0.42 * scenario["after_retention_factor"] - quality_penalty)
        a_val = round(he0 + (a_target - he0) * (1.0 - math.exp(-g / 14.0)), 4)
        before_he.append([g, b_val])
        after_he.append([g, a_val])

    uncertainty_factors = []
    if stats["sequence_length"] < 300:
        uncertainty_factors.append(
            f"Uploaded sequence is {stats['sequence_length']} nt (<300 nt), limiting locus coverage."
        )
    if stats["percentages"]["ambiguous"] > 1.0:
        uncertainty_factors.append(
            f"Ambiguous bases account for {stats['percentages']['ambiguous']}% of the sequence."
        )
    ref_level = species["reference_data_availability"]["level"]
    if "Scarce" in ref_level or "Partial" in ref_level or "Unknown" in ref_level:
        uncertainty_factors.append(
            f"Reference data availability for {species['common_name']} is '{ref_level}'."
        )
    uncertainty_factors.append(
        "Before-and-after trajectories use predefined synthetic demonstration curves, not wet-lab or clinical predictions."
    )

    overall_uncertainty = (
        "High" if stats["quality_tier"] in ("Insufficient", "Low") or "Scarce" in ref_level
        else "Elevated"
    )

    return {
        "is_illustrative": True,
        "banner": "ILLUSTRATIVE SYNTHETIC SIMULATION — NOT VALIDATED GENETIC RISK OR EDITING GUIDANCE",
        "scenario_id": scenario_id if scenario_id in ILLUSTRATIVE_SCENARIOS else "bottleneck-recovery",
        "scenario_label": scenario["label"],
        "description": scenario["description"],
        "seed": int(seed),
        "before_label": "Baseline Synthetic Drift (Unguided)",
        "after_label": "Illustrative Synthetic Rescue Scenario",
        "summary": {
            "before_he_gen0": before_he[0][1],
            "before_he_gen50": before_he[-1][1],
            "after_he_gen50": after_he[-1][1],
            "illustrative_delta_he": round(after_he[-1][1] - before_he[-1][1], 4),
            "before_inbreeding_f_gen50": scenario["before_f_end"],
            "after_inbreeding_f_gen50": scenario["after_f_end"],
        },
        "series": [
            {"name": "Baseline (Synthetic Before)", "points": before_he},
            {"name": "Illustrative Rescue (Synthetic After)", "points": after_he},
        ],
        "research_uncertainty": {
            "overall_uncertainty": overall_uncertainty,
            "factors": uncertainty_factors,
        },
    }


def _load_demo_fasta_text(species: dict) -> tuple[str, str]:
    rel = species.get("sample_fasta_file")
    if rel:
        p = ROOT / rel
        if p.is_file():
            return p.read_text(encoding="utf-8"), f"repo-fixture:{rel}"
    fallback = (
        f">{species['id']}_demo_locus Synthetic demonstration DNA sequence (not real organismal reads)\n"
        "ATGGCCATTGTAATGGGCCGCTGAAAGGGTGCCCGATAGCTAGCTGATCGATCGATCGAT"
        "CGATNNNNACTGACTGACTGATCGTAGCTAGCTAGCTAGCATGCATGCATGCATGGCTAG"
        "CTAGCTAGCTGATCGATCGTAGCTAGCATCGATCGATGCTAGCTAGCATCGATCGTAGCT"
    )
    return fallback, "inline-synthetic-demo"


def inspect_and_simulate(payload: dict) -> dict:
    """Run Module 1 inspection + illustrative simulation and emit shared assessment_context."""
    if payload.get("measurements_only"):
        mode = payload.get("input_mode", "fasta")
        if mode not in ("fasta", "manual"):
            raise ValueError("Choose FASTA or manual input.")
        raw = payload.get("fasta_text")
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("Upload a FASTA file or paste a sequence before creating a report.")
        parsed = parse_iupac_fasta(raw, input_mode=mode)
        stats = compute_sequence_statistics(parsed)
        source = payload.get("source_name") or "Pasted sequence"
        # Do not infer species or population outcomes from a sequence file.
        context = {
            "schema": "dreamon.assessment.v1", "source_name": source, "measurements_only": True,
            "dataset_statistics": {key: stats[key] for key in (
                "sequence_length", "record_count", "sequence_sha256", "counts", "percentages",
                "gc_content_pct", "at_content_pct", "quality_tier", "records", "ambiguous_breakdown")},
            "validation_results": {"is_valid": True, "format": parsed["format"], "warnings": stats["warnings"]},
            "documented_limitations": ["The file alone cannot confirm species, origin or survival."],
        }
        return {"schema": "dreamon.inspector.v1", "title": "DNA file report", "source_name": source,
                "real_statistics": stats, "assessment_context": context}
    seed = int(payload.get("seed", 20260101))
    species_id = payload.get("species_id")
    scenario_id = str(payload.get("scenario_id") or "bottleneck-recovery")
    input_mode = str(payload.get("input_mode") or "fasta")
    if input_mode not in ("fasta", "manual"):
        raise ValueError(f"Unsupported input_mode: {input_mode!r}")

    catalogue = load_species_catalogue()
    species = get_species(species_id)
    fasta_text = (payload.get("fasta_text") or "").strip()
    source_name = str(payload.get("source_name") or "").strip()

    if not fasta_text:
        if payload.get("use_demo", False):
            fasta_text, demo_src = _load_demo_fasta_text(species)
            source_name = source_name or demo_src
        else:
            raise ValueError("No DNA sequence provided. Upload a FASTA file, paste sequence text, or load a sample.")

    parsed = parse_iupac_fasta(fasta_text, input_mode=input_mode)
    stats = compute_sequence_statistics(parsed)
    sim = build_illustrative_simulation(stats, species, scenario_id, seed)

    documented_limitations = [
        "Calculated nucleotide statistics (length, GC%, ambiguous counts) reflect only the uploaded sequence, not whole-genome diversity.",
        "Illustrative before-and-after trajectories use predefined synthetic demonstration curves and must NOT be interpreted as experimentally validated genetic risk.",
        "This tool does NOT design or recommend actionable CRISPR/genetic editing protocols.",
        f"Species catalogue mode: {catalogue['source_mode']} ({'demonstration metadata' if catalogue['is_demonstration_data'] else 'repository catalogue'}).",
    ]

    # Shared structured assessment object consumed by Module 2 (Copilot), Module 3 (Evidence), Module 4 (Export)
    # Deliberately EXCLUDES raw DNA sequence text so external AI calls never receive raw genomic sequences.
    assessment_context = {
        "schema": "dreamon.assessment.v1",
        "seed": seed,
        "source_name": source_name or "manual_or_uploaded_input",
        "species": {
            "id": species["id"],
            "common_name": species["common_name"],
            "scientific_name": species["scientific_name"],
            "iucn_status": species["iucn_status"],
            "surviving_founders": species["surviving_founders"],
            "closest_surrogate": species["closest_surrogate"],
            "reference_data_availability": species["reference_data_availability"],
            "climate_vulnerability": species["climate_vulnerability"],
            "documented_concerns": species["documented_concerns"],
            "evidence_gaps": species["evidence_gaps"],
            "literature_query": species["literature_query"],
            "is_demonstration_data": species["is_demonstration_data"],
            "catalogue_mode": catalogue["source_mode"],
        },
        "dataset_statistics": {
            "sequence_length": stats["sequence_length"],
            "record_count": stats["record_count"],
            "sequence_sha256": stats["sequence_sha256"],
            "counts": stats["counts"],
            "percentages": stats["percentages"],
            "ambiguous_breakdown": stats["ambiguous_breakdown"],
            "gc_content_pct": stats["gc_content_pct"],
            "at_content_pct": stats["at_content_pct"],
            "quality_tier": stats["quality_tier"],
            "records": stats["records"],
        },
        "validation_results": {
            "is_valid": True,
            "format": parsed["format"],
            "warnings": stats["warnings"],
        },
        "illustrative_simulation": {
            "is_illustrative": sim["is_illustrative"],
            "banner": sim["banner"],
            "scenario_id": sim["scenario_id"],
            "scenario_label": sim["scenario_label"],
            "summary": sim["summary"],
            "research_uncertainty": sim["research_uncertainty"],
        },
        "evidence_availability": {
            "reference_data": species["reference_data_availability"],
            "literature_source": "Europe PMC REST API (live queryable; never fabricated)",
        },
        "documented_limitations": documented_limitations,
    }

    return {
        "schema": "dreamon.inspector.v1",
        "title": f"Genomic Inspection & Illustrative Simulation — {species['common_name']}",
        "source_name": assessment_context["source_name"],
        "real_statistics": stats,
        "illustrative_simulation": sim,
        "species": assessment_context["species"],
        "documented_limitations": documented_limitations,
        "assessment_context": assessment_context,
    }


def run(payload: dict) -> dict:
    """DREAMON envelope-compatible entrypoint for automated contract checks."""
    out = inspect_and_simulate({**payload, "use_demo": payload.get("use_demo", True)})
    st = out["real_statistics"]
    sim = out["illustrative_simulation"]
    return {
        "title": out["title"],
        "headline": (
            f"Real sequence stats: {st['sequence_length']} nt, {st['gc_content_pct']}% GC, "
            f"{st['counts']['ambiguous_total']} ambiguous bases ({st['quality_tier']} quality). "
            f"Illustrative synthetic delta He: +{sim['summary']['illustrative_delta_he']}."
        ),
        "metrics": [
            {"id": "IN-M1", "label": "Sequence length (Real)", "value": st["sequence_length"],
             "unit": "nt", "kind": "count", "cites": ["IN-S1"]},
            {"id": "IN-M2", "label": "GC content (Real)", "value": st["gc_content_pct"],
             "unit": "%", "kind": "ratio", "cites": ["IN-S2"]},
            {"id": "IN-M3", "label": "Ambiguous bases (Real)", "value": st["counts"]["ambiguous_total"],
             "unit": "nt", "kind": "count", "cites": ["IN-S3"]},
            {"id": "IN-M4", "label": "Illustrative delta He (Synthetic)",
             "value": sim["summary"]["illustrative_delta_he"], "unit": "He", "kind": "index",
             "note": "synthetic example only", "cites": ["IN-S4"]},
        ],
        "tables": [
            {
                "id": "IN-T1",
                "label": "Calculated FASTA record summary",
                "columns": ["primary_id", "accession_token", "length", "gc_pct", "ambiguous_count"],
                "rows": [
                    [r["primary_id"], r["accession_token"], r["length"], r["gc_pct"], r["ambiguous_count"]]
                    for r in st["records"]
                ],
            }
        ],
        "charts": [
            {
                "id": "IN-C1",
                "kind": "bar",
                "label": "Nucleotide composition (Real calculated counts)",
                "x_label": "count",
                "y_label": "base",
                "series": [{
                    "name": "Nucleotides",
                    "points": [
                        ["A", st["counts"]["A"]],
                        ["T/U", st["counts"]["T"]],
                        ["G", st["counts"]["G"]],
                        ["C", st["counts"]["C"]],
                        ["Ambiguous", st["counts"]["ambiguous_total"]],
                    ],
                }],
            },
            {
                "id": "IN-C2",
                "kind": "line",
                "label": f"{sim['scenario_label']} (ILLUSTRATIVE SYNTHETIC)",
                "x_label": "generation",
                "y_label": "He (illustrative)",
                "series": sim["series"],
            },
        ],
        "citations": [
            {"id": "IN-S1", "kind": "input", "label": "Uploaded/parsed FASTA sequence",
             "value": f"{st['sequence_sha256']} ({st['sequence_length']} nt, {st['record_count']} records)",
             "detail": "Real sequence length calculated after whitespace & gap normalization."},
            {"id": "IN-S2", "kind": "computation", "label": "GC content formula",
             "value": "(G + C) / (A + T + G + C) * 100",
             "detail": "Computed strictly over canonical A/T/G/C bases; ambiguous IUPAC characters excluded."},
            {"id": "IN-S3", "kind": "computation", "label": "Ambiguous IUPAC detection",
             "value": f"{st['counts']['ambiguous_total']} bases ({st['percentages']['ambiguous']}%)",
             "detail": "Detects N and IUPAC ambiguity codes R,Y,W,S,M,K,B,D,H,V."},
            {"id": "IN-S4", "kind": "assumption", "label": "Illustrative synthetic curves",
             "value": sim["scenario_id"],
             "detail": sim["banner"]},
        ],
        "assumptions": [
            "Real nucleotide metrics apply only to the inspected sequence window.",
            "Illustrative simulation trajectories are predefined synthetic examples.",
        ],
        "limitations": out["documented_limitations"],
        "gates": [],
    }
