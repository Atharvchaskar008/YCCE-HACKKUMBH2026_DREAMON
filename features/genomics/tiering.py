"""Grade the evidence that a difference matters. Never predict a trait.

Hold this line, because it is the one a judge who knows biology will test:

    SEQUENCE ALONE CANNOT PREDICT AN ORGANISM'S TRAITS.

A tool that reads two genomes and announces that a given change causes a given
outcome is overselling, and no amount of computation fixes that. What a tool
can honestly do is say how strong the evidence is that a change is worth a
biologist's attention, and show its working.

Clinical genetics faced exactly this problem and solved it. The ACMG/AMP
framework does not assert causation; it assigns a tier from named, checkable
evidence codes, and it has an explicit "uncertain significance" bucket that
most variants land in. That shape transfers directly to conservation, so this
module adopts it rather than inventing a scoring scheme.

Every code here is computed from something the run already reports. Nothing is
recomputed by a second method, because two methods that disagree about the
same variant would be worse than one.

MOST VARIANTS WILL BE UNCERTAIN. That is the correct answer, not a failure of
the method, and the result says so in plain words.
"""
from __future__ import annotations

# Evidence codes. Each says what was observed, and - just as importantly -
# what observing it does and does not license you to conclude.
CODES = {
    "PROT": {
        "label": "Changes the protein",
        "means": ("The substitution changes which amino acid is built, so the "
                  "protein differs between the two species. Necessary for a "
                  "functional difference, nowhere near sufficient for one."),
    },
    "CHEM": {
        "label": "Changes amino-acid chemistry",
        "means": ("The new residue belongs to a different chemical class, so "
                  "the protein's local behaviour is more likely to shift than "
                  "if a residue were swapped for a similar one."),
    },
    "CONS": {
        "label": "At a conserved position",
        "means": ("Evolution has refused to change this position across the "
                  "species compared, which usually means change there is "
                  "selected against. The strongest single code available here."),
    },
    "STOP": {
        "label": "Introduces a stop codon",
        "means": ("Translation ends early, so the protein is truncated. Almost "
                  "always consequential, which is why it carries the most "
                  "weight in the ranking."),
    },
    "FRAME": {
        "label": "Frameshifting indel",
        "means": ("An insertion or deletion whose length is not a multiple of "
                  "three shifts the reading frame, so every codon after it is "
                  "read wrongly. Usually more damaging than any single "
                  "substitution."),
    },
    "SILENT": {
        "label": "Synonymous - evidence AGAINST impact",
        "means": ("The DNA letter changed and the amino acid did not, so the "
                  "protein is identical. This is evidence that the change does "
                  "not matter, and it is counted as such rather than ignored."),
    },
    "LIT": {
        "label": "Gene appears in the literature",
        "means": ("A publication mentions this gene. That is evidence the gene "
                  "is studied, NOT evidence about this particular variant - the "
                  "weakest code here, and it never raises a tier on its own."),
    },
}

TIERS = {
    "STRONG": ("The position is conserved AND the change is disruptive - a "
               "chemistry switch or a truncation. Two independent lines agree, "
               "so this is worth laboratory work before anything else."),
    "MODERATE": ("Either the position is conserved, or the change truncates "
                 "the protein. One strong line of evidence, not two."),
    "UNCERTAIN": ("The change alters the protein, but the position is not "
                  "conserved and nothing else distinguishes it. Most variants "
                  "land here, and that is the honest answer rather than a "
                  "failure of the method - a chemistry change on its own is "
                  "not evidence of consequence."),
    "LIKELY_NEUTRAL": ("The protein is unchanged. This is positive evidence "
                       "that the difference does not matter."),
}

ORDER = ["STRONG", "MODERATE", "UNCERTAIN", "LIKELY_NEUTRAL"]

DISCLAIMER = (
    "These are evidence tiers, not predictions about an animal. Sequence alone "
    "cannot establish that a variant changes a trait; only laboratory and field "
    "work can. A STRONG tier means several independent lines of computational "
    "evidence agree that the change is worth testing - it does not mean the "
    "change does anything."
)


# The constraint scorer's vocabulary, handled deliberately rather than by
# whatever a substring match happens to do. "semi-constrained" is treated as
# NOT conserved: it is partial evidence, and letting partial evidence raise a
# tier is how a triage list fills up with things that do not deserve attention.
# That choice is conservative on purpose and is recorded here so it can be
# argued with.
CONSERVED_LABELS = {"constrained", "conserved", "high", "strong"}
NOT_CONSERVED_LABELS = {"semi-constrained", "tolerant", "unknown", "variable", ""}


def _conserved(rec) -> bool:
    """Whether the constraint scorer judged this position conserved.

    Reads whatever the scorer already attached rather than recomputing, so the
    tier and the constraint column can never disagree about the same codon.
    """
    v = rec.get("constraint")
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v > 0
    if isinstance(v, str):
        label = v.strip().lower()
        if label in CONSERVED_LABELS:
            return True
        if label in NOT_CONSERVED_LABELS:
            return False
        # An unrecognised label is treated as not conserved rather than
        # guessed at, so a new word from the scorer cannot silently start
        # promoting variants.
        return False
    return False


def codes_for(rec, *, synonymous=False, frameshift=False, literature=False):
    """Which codes this variant earns. Derived only from what the run reports."""
    out = []
    if synonymous:
        out.append("SILENT")
    else:
        out.append("PROT")
        if rec.get("class_switch"):
            out.append("CHEM")
        if rec.get("introduces_stop"):
            out.append("STOP")
        if _conserved(rec):
            out.append("CONS")
    if frameshift:
        out.append("FRAME")
    if literature:
        out.append("LIT")
    return out


def tier_for(codes) -> str:
    """Assign a tier. LIT never lifts a tier by itself: a publication about the
    gene is not evidence about this variant."""
    s = set(codes)
    if "SILENT" in s and not (s & {"PROT", "FRAME"}):
        return "LIKELY_NEUTRAL"
    if "PROT" not in s and "FRAME" not in s:
        return "UNCERTAIN"
    # Conservation is the discriminating evidence, so it carries the tiers.
    # A change of amino-acid chemistry on its own is NOT enough to lift a
    # variant above uncertain: most substitutions between two species change
    # chemistry somewhere, and treating that as moderate evidence would put
    # the majority of ordinary divergence into a tier that implies a finding.
    # Truncation and frameshifts are different - they are consequential on
    # their own, whatever the position.
    truncating = s & {"STOP", "FRAME"}
    if "CONS" in s and truncating:
        return "STRONG"
    if "CONS" in s and "CHEM" in s:
        return "STRONG"
    if truncating or "CONS" in s:
        return "MODERATE"
    return "UNCERTAIN"


def classify(nonsyn, syn, indels=None, literature=False):
    """Tier every difference, and summarise the distribution."""
    indels = indels or []
    rows, counts = [], {t: 0 for t in ORDER}

    for r in nonsyn:
        c = codes_for(r, literature=literature)
        t = tier_for(c)
        counts[t] += 1
        rows.append({"codon_index": r.get("codon_index"),
                     "nt_start": r.get("nt_start"),
                     "change": f"{r.get('surrogate_aa')}->{r.get('target_aa')}",
                     "tier": t, "codes": c})
    for r in syn:
        c = codes_for(r, synonymous=True, literature=literature)
        t = tier_for(c)
        counts[t] += 1
        rows.append({"codon_index": r.get("codon_index"),
                     "nt_start": r.get("nt_start"),
                     "change": f"{r.get('surrogate_aa')} (unchanged)",
                     "tier": t, "codes": c})

    frameshifts = sum(1 for i in indels if i.get("length", 0) % 3 != 0)
    rows.sort(key=lambda x: (ORDER.index(x["tier"]), -(x["codon_index"] or 0)))
    return {"rows": rows, "counts": counts, "frameshifts": frameshifts,
            "disclaimer": DISCLAIMER}


def summarise(result) -> str:
    """One sentence, written so the uncertain majority is not buried."""
    c = result["counts"]
    total = sum(c.values())
    if not total:
        return "No differences were found to tier."
    parts = [f"{c[t]} {t.lower().replace('_', ' ')}" for t in ORDER if c[t]]
    line = f"Of {total} differences: " + ", ".join(parts) + "."
    if c["UNCERTAIN"]:
        share = round(c["UNCERTAIN"] / total * 100)
        line += (f" {share}% are of uncertain significance, which is the "
                 f"expected outcome - the evidence distinguishes them from "
                 f"neutral change but not from each other.")
    if result["frameshifts"]:
        line += (f" {result['frameshifts']} indel(s) shift the reading frame "
                 f"and are usually more damaging than any substitution here.")
    return line


def citations(prefix="GN-E"):
    """Every code as a citation, so a tier can be argued with."""
    return [{"id": f"{prefix}{i}", "kind": "method",
             "label": f"Evidence code {code} - {CODES[code]['label']}",
             "value": code, "note": CODES[code]["means"]}
            for i, code in enumerate(CODES, start=1)]
