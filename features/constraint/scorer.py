"""
Zoonomia-style evolutionary constraint scorer using the three real felid TRPV3
orthologs held locally (Panthera tigris, Panthera leo, Felis catus).

Honest framing: this is a Zoonomia-style constraint score computed strictly
from the 3 local felid orthologs, NOT the 240-mammal Zoonomia alignment.
For unrelated loci with no local 3-ortholog alignment, the multiplier stays 1.0
and the label is reported as "unknown".
"""
import difflib
from functools import lru_cache
from pathlib import Path

from shared.bio import parse_fasta, translate

REAL_GENOMICS = Path(__file__).resolve().parent.parent.parent / "real_data" / "genomics"

CONSTRAINED_MULTIPLIER = 1.5
SEMI_CONSTRAINED_MULTIPLIER = 1.1
TOLERANT_MULTIPLIER = 0.5


def _aa_map(ref_aa, query_aa):
    """Map each ref amino-acid index to aligned query aa (or '-' for gap)."""
    out = ["-"] * len(ref_aa)
    sm = difflib.SequenceMatcher(None, ref_aa, query_aa, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace"):
            span = min(i2 - i1, j2 - j1)
            for k in range(span):
                out[i1 + k] = query_aa[j1 + k]
    return out


@lru_cache(maxsize=1)
def felid_trpv3_constraint_profile():
    """
    Build per-codon constraint tiers on the 792-codon Panthera leo TRPV3 frame
    from the 3 local felid orthologs (tiger, lion, cat).
    """
    tiger_seq = parse_fasta((REAL_GENOMICS / "panthera_tigris_TRPV3_cds.fasta").read_text(encoding="utf-8"))[0][1]
    lion_seq = parse_fasta((REAL_GENOMICS / "panthera_leo_TRPV3_cds.fasta").read_text(encoding="utf-8"))[0][1]
    cat_seq = parse_fasta((REAL_GENOMICS / "felis_catus_TRPV3_cds.fasta").read_text(encoding="utf-8"))[0][1]

    pt = translate(tiger_seq)
    pl = translate(lion_seq)
    pc = translate(cat_seq)

    cat_on_lion = _aa_map(pl, pc)
    tiger_on_lion = _aa_map(pl, pt)

    # Raw conservation per lion codon index
    raw_match = []
    for i in range(len(pl)):
        aas = (pl[i], cat_on_lion[i], tiger_on_lion[i])
        if "-" in aas:
            raw_match.append(0)
        elif aas[0] == aas[1] == aas[2]:
            raw_match.append(3)
        elif aas[0] == aas[1] or aas[0] == aas[2] or aas[1] == aas[2]:
            raw_match.append(2)
        else:
            raw_match.append(1)

    # Smooth with +-2 codon local window to separate isolated conserved sites
    # from multi-residue hypervariable/indel blocks
    tiers = []
    for i, cnt in enumerate(raw_match):
        lo = max(0, i - 2)
        hi = min(len(raw_match), i + 3)
        flank_all_conserved = all(raw_match[j] == 3 for j in range(lo, hi) if j != i)
        if cnt == 3 and flank_all_conserved:
            tiers.append(("constrained", CONSTRAINED_MULTIPLIER))
        elif cnt == 3:
            tiers.append(("constrained", CONSTRAINED_MULTIPLIER))
        elif cnt == 2 and flank_all_conserved:
            tiers.append(("semi-constrained", SEMI_CONSTRAINED_MULTIPLIER))
        else:
            tiers.append(("tolerant", TOLERANT_MULTIPLIER))

    return {
        "lion_seq": lion_seq,
        "lion_aa": pl,
        "tiger_aa": pt,
        "cat_aa": pc,
        "tiers": tiers,
    }


def _match_surrogate_to_lion(surrogate_aa, lion_aa):
    """Return {surrogate_codon_idx: lion_codon_idx} if surrogate is TRPV3-homologous, else None."""
    if not surrogate_aa or len(surrogate_aa) < 100:
        return None
    # Quick k-mer anchor screen (6-aa peptides) before SequenceMatcher
    k = 6
    lion_kmers = {lion_aa[i : i + k] for i in range(len(lion_aa) - k + 1)}
    hits = sum(1 for i in range(0, len(surrogate_aa) - k + 1, 3) if surrogate_aa[i : i + k] in lion_kmers)
    checks = max(1, len(range(0, len(surrogate_aa) - k + 1, 3)))
    if hits / checks < 0.4:
        return None

    sm = difflib.SequenceMatcher(None, surrogate_aa, lion_aa, autojunk=False)
    if sm.ratio() < 0.7:
        return None
    mapping = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace"):
            span = min(i2 - i1, j2 - j1)
            for off in range(span):
                mapping[i1 + off] = j1 + off
    return mapping


def apply_constraint(surrogate_seq, orf_start, nonsyn_records):
    """
    Apply Zoonomia-style evolutionary constraint multiplier from the 3 local
    felid TRPV3 orthologs onto nonsynonymous candidate records.
    Returns summary metadata dict.
    """
    prof = felid_trpv3_constraint_profile()
    sur_aa = translate(surrogate_seq, orf_start % 3)
    # Offset by orf_start codon index if orf_start > 2
    codon_offset = orf_start // 3
    mapping = _match_surrogate_to_lion(sur_aa[codon_offset:], prof["lion_aa"])

    if mapping is None:
        for r in nonsyn_records:
            r["constraint"] = "unknown"
            r["constraint_multiplier"] = 1.0
        return {
            "applied": False,
            "source_label": "unknown (no local 3-ortholog alignment for this locus)",
            "constrained_hits": 0,
            "tolerant_hits": 0,
        }

    tiers = prof["tiers"]
    constrained_hits = 0
    tolerant_hits = 0
    for r in nonsyn_records:
        lion_idx = mapping.get(r["codon_index"])
        if lion_idx is None or not (0 <= lion_idx < len(tiers)):
            r["constraint"] = "unknown"
            r["constraint_multiplier"] = 1.0
            continue
        tier, mult = tiers[lion_idx]
        r["constraint"] = tier
        r["constraint_multiplier"] = mult
        r["priority"] = round(r["priority"] * mult, 3)
        if tier == "constrained":
            constrained_hits += 1
        elif tier == "tolerant":
            tolerant_hits += 1

    return {
        "applied": True,
        "source_label": "Zoonomia-style constraint from the 3 orthologs held locally (Panthera tigris, Panthera leo, Felis catus TRPV3)",
        "constrained_hits": constrained_hits,
        "tolerant_hits": tolerant_hits,
    }
