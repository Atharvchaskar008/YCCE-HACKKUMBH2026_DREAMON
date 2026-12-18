"""Offline conservation evidence for the exact CDS records in the reference bundle."""
import hashlib
import json
import math
from pathlib import Path

CACHE = Path(__file__).resolve().parents[2] / "real_data/constraint/phyloP241wayBW.json"
REAL = "Zoonomia 241-mammal phyloP (hg38 projection)"
LOCAL = "Local three-felid TRPV3 proxy"
UNKNOWN = "unknown"


def _project(sequence, cache):
    key = hashlib.sha256(sequence.encode("ascii")).hexdigest()
    for gene, locus in cache.items():
        projection = locus["projections"].get(key)
        if projection is None:
            continue
        # Genomic positions are zero based. Reverse the entire spliced list on
        # the minus strand so codons crossing exon boundaries stay in frame.
        bases = [(int(start) + offset, value)
                 for start, block in sorted(locus["scores"].items(), key=lambda x: int(x[0]))
                 for offset, value in enumerate(block)]
        if locus["strand"] == "-":
            bases.reverse()
        mapped = {}
        for first, end, reference in projection["blocks"]:
            for codon in range(first, end):
                pos = 3 * (reference + codon - first)
                triplet = bases[pos:pos + 3]
                if len(triplet) != 3 or any(v is None or not math.isfinite(v) for _, v in triplet):
                    continue
                coords = locus["chrom"] + ":" + ",".join(str(i) for i, _ in triplet)
                mapped[codon] = (coords, round(sum(v for _, v in triplet) / 3, 4))
        return mapped, f"{gene} via {locus['transcript']} ({locus['strand']})"
    return {}, "No exact CDS projection"


def conservation_evidence(sequence, start, code, records):
    """Prefer measured conservation, then the existing proxy, for each reported change.

    The two scales are kept separate. This read-only layer cannot change the
    existing ranking, input digest, or downstream simulation.
    """
    if code != "standard" or start % 3:
        mapped, detail = {}, "No projection for this genetic code or reading frame"
    else:
        try:
            mapped, detail = _project(sequence, json.loads(CACHE.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            mapped, detail = {}, "Conservation cache missing or unreadable"

    counts = {REAL: 0, LOCAL: 0, UNKNOWN: 0}
    rows = []
    for rec in records:
        coords = score = tier = UNKNOWN
        idx = start // 3 + rec["codon_index"]
        if idx in mapped:
            source = REAL
            coords, score = mapped[idx]
        elif rec.get("constraint", UNKNOWN) != UNKNOWN:
            source = LOCAL
            tier = rec["constraint"]
        else:
            source = UNKNOWN
        counts[source] += 1
        if len(rows) < 25:
            rows.append([rec["codon_index"], source, coords, score, tier])

    sources = ", ".join(f"{n} {label}" for label, n in counts.items() if n)
    if not records:
        sources = "No nonsynonymous changes to assess"
    note = f"{sources}. {detail}."
    citation = {
        "id": "GN-S13", "kind": "computation", "label": "Conservation evidence by codon",
        "value": note,
        "detail": ("Mean of three UCSC hg38 phyloP241wayBW scores projected by protein alignment. "
                   "Positive scores indicate conservation and negative scores indicate acceleration. "
                   "Unmapped codons use GN-S12 when available. Neither source changes the GN-S9 ranking. "
                   "See real_data/inputdata.md section 5 for references and coverage."),
    }
    metric = {
        "id": "GN-M25", "label": "Nonsynonymous changes with conservation evidence",
        "value": counts[REAL] + counts[LOCAL], "unit": "codons", "kind": "count",
        "note": note, "cites": ["GN-S13", "GN-S12"],
    }
    table = {
        "id": "GN-T4", "label": "Conservation evidence for the changes in GN-T1",
        "columns": ["codon", "source", "hg38 bases (0-based)", "mean phyloP", "proxy tier"],
        "rows": rows or [[UNKNOWN, "No changes", UNKNOWN, UNKNOWN, UNKNOWN]],
        "note": "Coordinates follow transcript order. Proxy tiers and phyloP use different scales.",
    }
    return citation, metric, table
