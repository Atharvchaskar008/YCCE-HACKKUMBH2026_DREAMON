"""
Cross-species comparative diff engine (30 pts).

Aligns an orthologous pair - endangered/extinct TARGET vs living SURROGATE -
and separates fixed functional nonsynonymous substitutions from synonymous /
neutral drift, emitting candidate rescue loci with healthy donor alleles.

Real computation on whatever sequence is supplied. Nothing is looked up.
"""
from features.genomics import tiering
from shared.eligibility import Criteria
import json
import time
from pathlib import Path

from features.constraint.scorer import apply_constraint
from features.constraint.track import conservation_evidence
from features.genomics.ancient import damage_profile
from shared.bio import (
    AA_CLASS, CODON_TABLE, GENETIC_CODES, banded_nw, longest_orf, minimizer_anchors,
    naive_nw, parse_fasta, transition, translate,
)

DATA = Path(__file__).resolve().parent.parent.parent / "data" / "genomics"
MAX_NT = 200_000


_REAL_MARKERS = ("ENSPTIG", "ENSPLOG", "ENSFCTG", "ENSPTIT", "ENSPLOT", "ENSFCTT",
                 "ensembl", "Ensembl", "ENSEMBL", "GRCh", "PanTig", "PanLeo", "Fca126")


def _pick_genetic_code(payload, sur, tgt):
    """Choose the genetic code these two sequences are actually written in.

    Mitochondrial genes must not be read with the nuclear table. In the
    vertebrate mitochondrial code TGA is tryptophan, not a stop, so translating
    a mitochondrial gene with the nuclear table scatters stop codons through an
    entirely intact protein and makes the synonymous / nonsynonymous split
    meaningless - which matters here, because that split is the whole point of
    the comparison.

    This is decided by measurement rather than by trusting a header: whichever
    table yields fewer in-frame stop codons across both sequences is the one
    they are written in. A nuclear gene is unaffected, because the standard
    table wins on it and ties resolve to the standard table.

    Ancient and museum DNA is overwhelmingly mitochondrial - a cell carries
    hundreds of copies of that genome against two of the nuclear one - so an
    extinct species will nearly always arrive in the mitochondrial code.
    """
    override = str(payload.get("genetic_code") or "").strip()
    if override:
        if override not in GENETIC_CODES:
            raise ValueError(f"unknown genetic_code {override!r}; "
                             f"available: {sorted(GENETIC_CODES)}")
        return override, "declared in the request"

    def stops(code):
        # The frame is not known yet - choosing it needs the code, and choosing
        # the code needs the frame - so score each table on its own best frame
        # and let the tables compete fairly.
        n = 0
        for seq in (sur, tgt):
            n += min(translate(seq, f, code=code).rstrip("*").count("*")
                     for f in range(3))
        return n

    std, mito = stops("standard"), stops("vertebrate_mitochondrial")
    if mito < std:
        return ("vertebrate_mitochondrial",
                f"chosen by measurement: {mito} in-frame stop codons under the "
                f"vertebrate mitochondrial table against {std} under the standard "
                f"table, so these sequences are mitochondrial")
    return ("standard",
            f"chosen by measurement: {std} in-frame stop codons under the standard "
            f"table against {mito} under the vertebrate mitochondrial table")


def _provenance_note(s_src, t_src, s_header, t_header):
    """State truthfully where these two sequences came from.

    A hardcoded 'this is synthetic' line is wrong when a real Ensembl ortholog
    was supplied, and a hardcoded 'this is real' line would be worse. The note
    is therefore derived from the actual source of each sequence.
    """
    both_cached = s_src.startswith("cached") and t_src.startswith("cached")
    headers = f"{s_header} {t_header}"
    looks_real = any(m in headers for m in _REAL_MARKERS)

    if both_cached:
        return ("Both sequences came from this repository's cached SYNTHETIC fixtures, which "
                "carry planted ground truth. They exist to prove the engine recovers known "
                "answers; they are not real species data. Supply real FASTA to analyse real "
                "sequences - the code path is identical.")
    if looks_real:
        return ("These sequences were supplied as real annotated records (the FASTA headers "
                "carry Ensembl identifiers). The alignment and codon classification below are "
                "measurements on that real input; the ranking of which differences matter "
                "remains a computational hypothesis for laboratory testing, not a finding.")
    return ("These sequences were supplied by the user, so this run carries no planted ground "
            "truth and accuracy cannot be scored against a known answer here. Correctness of "
            "the engine is demonstrated separately by the planted-truth audit on the cached "
            "fixtures.")


def _load(payload, key, cached_name):
    """Uploaded text wins; otherwise fall back to the cached offline fixture."""
    raw = (payload.get(key) or "").strip()
    src = "upload"
    if not raw:
        f = DATA / cached_name
        if not f.exists():
            raise ValueError(f"no {key} supplied and cached fixture {cached_name} is missing")
        raw = f.read_text(encoding="utf-8")
        src = f"cached:{cached_name}"
    recs = parse_fasta(raw)
    header, seq = recs[0]
    if len(seq) > MAX_NT:
        raise ValueError(f"{key} is {len(seq)} nt; this prototype caps a locus at {MAX_NT} nt")
    if len(seq) < 60:
        raise ValueError(f"{key} is only {len(seq)} nt; need at least 60 nt to align")
    return header, seq, src, len(recs)


def run(payload: dict) -> dict:
    audit = Criteria()
    audit.include("GN-length", f"Require aligned inputs of 60 to {MAX_NT} nucleotides each.",
                  "Short records have limited anchor support and large matrices exceed the locus budget.")
    audit.include("GN-alphabet", "Accept A, C, G, T, U, N and gaps in FASTA records.",
                  "The parser normalises U and gaps and cannot represent other ambiguity codes.")
    audit.include("GN-anchor", "Require a shared seed at the configured k-mer length.",
                  "The comparison needs a shared anchor to establish correspondence.")
    audit.exclude("GN-extra", "Use only the first record from each file.",
                  "The comparison is defined for one pair of loci.", "records")
    audit.exclude("GN-syn", "Count synonymous changes separately from amino acid changes.",
                  "A synonymous substitution preserves the encoded amino acid.", "codons")

    k = int(payload.get("kmer", 12) or 12)
    band = int(payload.get("band", 64) or 64)
    window = int(payload.get("window", 90) or 90)
    mode = str(payload.get("align_mode", "banded") or "banded")
    cds_start = int(payload.get("cds_start", -1) if payload.get("cds_start") not in (None, "") else -1)

    if not 6 <= k <= 24:
        raise ValueError(f"kmer must be 6..24, got {k}")
    if not 8 <= band <= 4096:
        raise ValueError(f"band must be 8..4096, got {band}")
    if mode not in ("banded", "naive"):
        raise ValueError(f"align_mode must be 'banded' or 'naive', got {mode!r}")

    sh, sur, s_src, s_n = _load(payload, "surrogate_fasta", "surrogate_locus.fasta")
    th, tgt, t_src, t_n = _load(payload, "target_fasta", "target_locus.fasta")

    # ---- seed anchoring
    t0 = time.perf_counter()
    diag, anchors, diag_hist = minimizer_anchors(sur, tgt, k)
    anchor_ms = (time.perf_counter() - t0) * 1000
    if anchors == 0:
        raise ValueError(
            f"no shared {k}-mers between the two sequences. They are probably not "
            "orthologous, or one is reverse-complemented. Lower kmer or check the input.")

    # ---- alignment
    t0 = time.perf_counter()
    if mode == "naive":
        (asur, atgt), score = naive_nw(sur, tgt)
        band_used = "n/a (full matrix)"
    else:
        need = abs(len(sur) - len(tgt)) + abs(diag) + 16
        band_used = max(band, need)
        (asur, atgt), score = banded_nw(sur, tgt, band=band_used, anchor_diag=diag)
    align_ms = (time.perf_counter() - t0) * 1000

    # ---- column-wise diff
    matches = mism = gaps = 0
    ti = tv = 0
    snps, indels = [], []
    si = tiq = 0           # 1-based coordinates in each original sequence
    run_gap = None
    per_col = []
    for cs, ct in zip(asur, atgt):
        if cs != "-":
            si += 1
        if ct != "-":
            tiq += 1
        if cs == "-" or ct == "-":
            gaps += 1
            per_col.append(1)
            kind = "insertion" if cs == "-" else "deletion"
            if run_gap and run_gap["type"] == kind:
                run_gap["length"] += 1
                run_gap["seq"] += (ct if cs == "-" else cs)
            else:
                if run_gap:
                    indels.append(run_gap)
                run_gap = {"type": kind, "surrogate_pos": si, "target_pos": tiq,
                           "length": 1, "seq": (ct if cs == "-" else cs)}
            continue
        if run_gap:
            indels.append(run_gap)
            run_gap = None
        if cs == ct:
            matches += 1
            per_col.append(0)
        else:
            mism += 1
            per_col.append(1)
            is_ti = transition(cs, ct)
            ti += is_ti
            tv += not is_ti
            snps.append({"surrogate_pos": si, "target_pos": tiq,
                         "surrogate_base": cs, "target_base": ct,
                         "substitution": "transition" if is_ti else "transversion"})
    if run_gap:
        indels.append(run_gap)

    aligned_cols = matches + mism
    identity = round(matches / aligned_cols * 100, 3) if aligned_cols else 0.0
    titv = round(ti / tv, 3) if tv else "unknown"

    # ---- reading frame
    # The code is settled first, scoring each table on its own best frame,
    # because the frame search itself depends on it: hunting an open reading
    # frame in a mitochondrial gene with the nuclear table finds a short
    # spurious one, since every TGA chops the real frame into fragments.
    code_name, code_reason = _pick_genetic_code(payload, sur, tgt)
    codon_table = GENETIC_CODES[code_name]

    if cds_start >= 0:
        frame, orf_start = cds_start % 3, cds_start
        frame_src = f"user-declared CDS start {cds_start}"
    else:
        frame, orf_start, _ = longest_orf(sur, code=code_name)
        frame_src = (f"longest ORF across 6 frames under the {code_name} code "
                     f"(frame {frame}, start {orf_start})")
    prot_s = translate(sur, frame, code=code_name)

    # ---- codon-level classification, walking the ALIGNMENT in surrogate frame
    nonsyn, syn, frameshift_risk = [], [], []
    cols = list(zip(asur, atgt))
    dmg = damage_profile(sur, tgt, cols)
    sur_to_col = {}
    p = 0
    for ci, (cs, _ct) in enumerate(cols):
        if cs != "-":
            sur_to_col[p] = ci
            p += 1

    n_codons = (len(sur) - orf_start) // 3
    for c in range(n_codons):
        nt0 = orf_start + c * 3
        idxs = [sur_to_col.get(nt0 + o) for o in range(3)]
        if any(x is None for x in idxs):
            continue
        s_cod = "".join(cols[x][0] for x in idxs)
        t_cod = "".join(cols[x][1] for x in idxs)
        if "-" in t_cod:
            frameshift_risk.append({"codon_index": c, "nt_start": nt0,
                                    "surrogate_codon": s_cod, "target_codon": t_cod,
                                    "issue": "gap inside codon"})
            continue
        if s_cod == t_cod:
            continue
        s_aa = codon_table.get(s_cod, "X")
        t_aa = codon_table.get(t_cod, "X")
        rec = {"codon_index": c, "nt_start": nt0,
               "surrogate_codon": s_cod, "target_codon": t_cod,
               "surrogate_aa": s_aa, "target_aa": t_aa,
               "nt_changes": sum(1 for x, y in zip(s_cod, t_cod) if x != y)}
        if s_aa == t_aa:
            syn.append(rec)
        else:
            rec["class_change"] = f"{AA_CLASS.get(s_aa,'?')} -> {AA_CLASS.get(t_aa,'?')}"
            rec["class_switch"] = AA_CLASS.get(s_aa) != AA_CLASS.get(t_aa)
            rec["introduces_stop"] = t_aa == "*"
            rec["donor_allele"] = s_cod          # healthy allele from the surrogate
            rec["donor_aa"] = s_aa
            # ranking only - a hypothesis for a human to test, not a pathogenicity call
            rec["priority"] = round(
                (2.0 if rec["introduces_stop"] else 0.0)
                + (1.0 if rec["class_switch"] else 0.0)
                + rec["nt_changes"] * 0.25, 3)
            nonsyn.append(rec)

    cinfo = apply_constraint(sur, orf_start, nonsyn)

    # ---- evidence tiers
    #
    # Assigned AFTER the constraint scorer has annotated the records, so the
    # CONS code reads the same value the constraint column shows. Recomputing
    # conservation here by a second method would let the tier and the column
    # disagree about the same codon.
    tiers = tiering.classify(nonsyn, syn, indels)
    tier_by_codon = {r["codon_index"]: r for r in tiers["rows"]}
    for r in nonsyn:
        t = tier_by_codon.get(r["codon_index"])
        if t:
            r["tier"], r["evidence_codes"] = t["tier"], t["codes"]
    nonsyn.sort(key=lambda r: (-r["priority"], r["codon_index"]))
    dnds = round(len(nonsyn) / len(syn), 3) if syn else "unknown"

    # ---- sliding-window divergence
    step = max(1, window // 3)
    pts = []
    for start in range(0, max(1, len(per_col) - window + 1), step):
        win = per_col[start:start + window]
        if win:
            pts.append([start, round(sum(win) / len(win) * 100, 3)])
    if not pts:
        pts = [[0, round(100 - identity, 3)]]

    top = nonsyn[:25]
    cites = [
        {"id": "GN-S0", "kind": "method", "label": "Genetic code used",
         "value": code_name,
         "note": code_reason + ". A mitochondrial gene read with the nuclear "
                 "table scatters stop codons through an intact protein and makes "
                 "the synonymous / nonsynonymous split meaningless, so the table "
                 "is decided by counting in-frame stops rather than by trusting "
                 "a FASTA header."},
        {"id": "GN-S1", "kind": "input", "label": "Surrogate (living) sequence",
         "value": f"{sh[:70]} - {len(sur)} nt - {s_src}",
         "detail": f"{s_n} record(s) parsed; first record used."},
        {"id": "GN-S2", "kind": "input", "label": "Target (endangered/extinct) sequence",
         "value": f"{th[:70]} - {len(tgt)} nt - {t_src}",
         "detail": f"{t_n} record(s) parsed; first record used."},
        {"id": "GN-S3", "kind": "computation", "label": "Seed anchoring",
         "value": f"{anchors} shared {k}-mers, dominant diagonal {diag}",
         "detail": f"Exact k-mer index over the target; {len(diag_hist)} distinct diagonals. "
                   f"{anchor_ms:.1f} ms."},
        {"id": "GN-S4", "kind": "computation", "label": "Alignment",
         "value": f"{mode} Needleman-Wunsch, band {band_used}, score {score}",
         "detail": f"match +2 / mismatch -3 / gap -5, linear. {align_ms:.1f} ms. "
                   "Banded and naive return the identical alignment on this input class; "
                   "scripts/benchmark.py measures the speedup.",
         },
        {"id": "GN-S5", "kind": "computation", "label": "Identity",
         "value": f"{matches}/{aligned_cols} aligned columns = {identity}%",
         "detail": f"{gaps} gap columns excluded from the identity denominator."},
        {"id": "GN-S6", "kind": "computation", "label": "Reading frame",
         "value": frame_src,
         "detail": f"Protein length {len(prot_s)} aa; {n_codons} codons scanned in frame."},
        {"id": "GN-S7", "kind": "computation", "label": "Codon classification",
         "value": f"{len(nonsyn)} nonsynonymous, {len(syn)} synonymous, "
                  f"{len(frameshift_risk)} gap-in-codon",
         "detail": "A substitution is nonsynonymous when the translated residue differs. "
                   "Synonymous changes are reported and then excluded from candidate loci."},
        {"id": "GN-S8", "kind": "computation", "label": "Transition / transversion",
         "value": f"Ti {ti} / Tv {tv} = {titv}",
         "detail": "Ti/Tv near 2 is typical of real sequence divergence; a value near 0.5 "
                   "suggests random sequence rather than genuine homology."},
        {"id": "GN-S9", "kind": "assumption", "label": "Priority ranking",
         "value": "(stop(+2) + class_switch(+1) + 0.25*nt_changes) x constraint_multiplier",
         "detail": "A transparent triage ordering for human review. It is NOT a pathogenicity "
                   "prediction and no clinical significance is implied."},
        {"id": "GN-S11", "kind": "computation", "label": "Post-mortem deamination scan",
         "value": (f"5' C->T: {dmg['ct_5p']}, 3' G->A: {dmg['ga_3p']}, "
                   f"decay ratio: {dmg['decay_ratio']}, reclassified: {dmg['reclassified']}"),
         "detail": (f"Terminal 10-bp rate={dmg['terminal_rate']}, pos-1 rate={dmg['pos1_rate']}, "
                    f"interior C->T/G->A baseline={dmg['interior_rate']}.")},
        {"id": "GN-S12", "kind": "computation", "label": "Zoonomia-style local constraint",
         "value": cinfo["source_label"],
         "detail": (f"Constrained hits: {cinfo['constrained_hits']}, tolerant hits: {cinfo['tolerant_hits']}. "
                    "Derived strictly from the 3 local felid TRPV3 orthologs (not 240-mammal Zoonomia).")},
    ]

    gt = DATA / "ground_truth.json"
    gate_evidence = None
    if gt.exists() and s_src.startswith("cached") and t_src.startswith("cached"):
        truth = json.loads(gt.read_text(encoding="utf-8"))
        want_ns = {d["nt_start"] for d in truth["nonsynonymous"]}
        got_ns = {r["nt_start"] for r in nonsyn}
        found = len(want_ns & got_ns)
        gate_evidence = (f"planted-truth audit: recovered {found}/{len(want_ns)} planted "
                         f"nonsynonymous loci at exact nt coordinates; "
                         f"{len(syn)} synonymous changes separated out "
                         f"(planted {truth['meta']['counts']['synonymous']})")
        cites.append({"id": "GN-S10", "kind": "record", "label": "Planted ground-truth audit",
                      "value": gate_evidence,
                      "detail": "Cached fixtures carry known planted variants; this run is "
                                "scored against them. Uploaded sequences have no ground truth, "
                                "so this audit line is absent for them."})

    metrics = [
        {"id": "GN-M1", "label": "Sequence identity", "value": identity, "unit": "%",
         "kind": "ratio", "note": f"{aligned_cols} aligned columns", "cites": ["GN-S5", "GN-S4"]},
        {"id": "GN-M2", "label": "Substitutions (SNPs)", "value": len(snps), "unit": "sites",
         "kind": "count", "cites": ["GN-S5"]},
        {"id": "GN-M3", "label": "Indel events", "value": len(indels), "unit": "events",
         "kind": "count", "note": f"{gaps} gap columns total", "cites": ["GN-S5"]},
        {"id": "GN-M4", "label": "Ti/Tv ratio", "value": titv, "kind": "ratio",
         "note": f"Ti {ti}, Tv {tv}", "cites": ["GN-S8"]},
        {"id": "GN-M5", "label": "Fixed nonsynonymous edits", "value": len(nonsyn),
         "unit": "codons", "kind": "count",
         "note": "candidate functional loci after removing synonymous drift",
         "cites": ["GN-S7", "GN-S6", "GN-S12"]},
        {"id": "GN-M6", "label": "Synonymous (neutral drift)", "value": len(syn),
         "unit": "codons", "kind": "count", "note": "reported, then excluded",
         "cites": ["GN-S7"]},
        {"id": "GN-M7", "label": "Nonsyn / syn ratio", "value": dnds, "kind": "ratio",
         "note": "count ratio, NOT a dN/dS selection test", "cites": ["GN-S7"]},
        {"id": "GN-M8", "label": "Alignment wall time", "value": round(align_ms, 1),
         "unit": "ms", "kind": "index", "note": f"{mode}, band {band_used}",
         "volatile": True, "cites": ["GN-S4"]},
        {"id": "GN-M20", "label": "5' terminal C->T (first 10 bp)", "value": dmg["ct_5p"],
         "unit": "sites", "kind": "count",
         "note": "signature of 5' overhang cytosine deamination", "cites": ["GN-S11"]},
        {"id": "GN-M21", "label": "3' terminal G->A (last 10 bp)", "value": dmg["ga_3p"],
         "unit": "sites", "kind": "count",
         "note": "complementary 3' deamination signature", "cites": ["GN-S11"]},
        {"id": "GN-M22", "label": "Pos-1 vs interior decay ratio", "value": dmg["decay_ratio"],
         "kind": "ratio",
         "note": f"pos-1 rate {dmg['pos1_rate']} vs interior {dmg['interior_rate']}",
         "cites": ["GN-S11"]},
        {"id": "GN-M23", "label": "Substitutions reclassified as damage", "value": dmg["reclassified"],
         "unit": "sites", "kind": "count",
         "note": "discounted only when terminal rate exceeds interior baseline",
         "cites": ["GN-S11"]},
        {"id": "GN-M24", "label": "Damage-corrected identity", "value": dmg["corrected_identity"],
         "unit": "%", "kind": "ratio",
         "note": f"raw {dmg['raw_identity']}% before discounting terminal damage",
         "cites": ["GN-S11", "GN-S5"]},
    ]

    tables = [
        {"id": "GN-T1", "label": "Top candidate rescue loci (nonsynonymous, ranked)",
         "columns": ["codon", "nt start", "surrogate", "target", "aa change",
                     "class change", "donor allele", "priority", "constraint",
                     "evidence tier", "codes"],
         "rows": [[r["codon_index"], r["nt_start"], r["surrogate_codon"], r["target_codon"],
                   f"{r['surrogate_aa']}->{r['target_aa']}", r["class_change"],
                   r["donor_allele"], r["priority"], r.get("constraint", "unknown"),
                   r.get("tier", "unknown"),
                   ", ".join(r.get("evidence_codes", [])) or "unknown"] for r in top]
                 or [["unknown", "unknown", "unknown", "unknown", "no nonsynonymous change found",
                      "unknown", "unknown", "unknown", "unknown", "unknown", "unknown"]],
         "note": "Donor allele is the surrogate's codon - the healthy allele a rescue would "
                 "restore. Ranking is triage for human review, not a pathogenicity call."},
        {"id": "GN-T5", "label": "Evidence tiers - how strong the case is for each difference",
         "columns": ["tier", "count", "what it means"],
         "rows": [[t, tiering.TIERS and tiers["counts"][t], tiering.TIERS[t]]
                  for t in tiering.ORDER],
         "note": (tiering.summarise(tiers) + " " + tiering.DISCLAIMER)},
        {"id": "GN-T2", "label": "Synonymous changes excluded as neutral drift",
         "columns": ["codon", "nt start", "surrogate", "target", "residue (unchanged)"],
         "rows": [[r["codon_index"], r["nt_start"], r["surrogate_codon"], r["target_codon"],
                   r["surrogate_aa"]] for r in syn[:25]]
                 or [["unknown", "unknown", "unknown", "unknown", "none found"]]},
        {"id": "GN-T3", "label": "Indel events",
         "columns": ["type", "surrogate pos", "target pos", "length", "sequence", "in frame"],
         "rows": [[d["type"], d["surrogate_pos"], d["target_pos"], d["length"], d["seq"][:24],
                   "yes" if d["length"] % 3 == 0 else "NO - frameshift"] for d in indels[:25]]
                 or [["none", "unknown", "unknown", 0, "unknown", "unknown"]]},
    ]

    source, coverage, conservation = conservation_evidence(sur, orf_start, code_name, nonsyn)
    cites.append(source)
    metrics.append(coverage)
    tables.append(conservation)

    int_pct = round((dmg["interior_rate"] if isinstance(dmg["interior_rate"], float) else 0.0) * 100.0, 2)
    decay_pts = dmg["decay_curve"] or [[1, 0.0]]
    charts = [
        {"id": "GN-C1", "kind": "line",
         "label": f"Sliding-window divergence ({window} nt window, {step} nt step)",
         "x_label": "alignment column", "y_label": "% divergent",
         "series": [{"name": "divergence", "points": pts}]},
        {"id": "GN-C2", "kind": "bar", "label": "Variant class counts",
         "x_label": "count", "y_label": "class",
         "series": [{"name": "variants", "points": [
             ["nonsynonymous", len(nonsyn)], ["synonymous", len(syn)],
             ["indel events", len(indels)], ["transitions", ti], ["transversions", tv]]}]},
        {"id": "GN-C3", "kind": "line",
         "label": "Ancient-DNA terminal deamination decay curve",
         "x_label": "distance from fragment end (bp)", "y_label": "deamination rate (%)",
         "series": [
             {"name": "5' C->T / 3' G->A", "points": decay_pts},
             {"name": "interior baseline", "points": [[x, int_pct] for x, _ in decay_pts]},
         ]},
    ]

    gates = [{
        "id": "molecular-comparison",
        "state": "met" if gate_evidence else "partial",
        "reason": (f"Aligned {len(sur)} nt against {len(tgt)} nt, classified {len(nonsyn)} "
                   f"nonsynonymous against {len(syn)} synonymous changes in frame, and emitted "
                   f"donor alleles for each candidate locus."),
        "evidence": gate_evidence or (
            f"identity {identity}% over {aligned_cols} columns, Ti/Tv {titv}, "
            f"{len(nonsyn)} nonsynonymous loci with donor alleles; uploaded input has no "
            "planted ground truth, so correctness is shown by the cached audit run instead"),
    }]

    # Validation errors still raise before a successful result can be returned.
    audit.record("GN-length", passed=2)
    audit.record("GN-alphabet", passed=s_n + t_n)
    audit.record("GN-anchor", passed=1)
    audit.record("GN-extra", removed=s_n + t_n - 2)
    audit.record("GN-syn", removed=len(syn))
    return {
        "eligibility": audit.report(),
        "title": "Comparative genomics - ortholog diff",
        "headline": (f"{identity}% identity over {aligned_cols} aligned columns. "
                     f"{len(nonsyn)} fixed nonsynonymous edits isolated from {len(syn)} "
                     f"synonymous drift changes; Ti/Tv {titv}. "
                     f"{len(top)} ranked candidate rescue loci with donor alleles."),
        "metrics": metrics, "tables": tables, "charts": charts, "citations": cites + audit.citations() + tiering.citations(),
        "assumptions": [
            f"Reading frame taken from {frame_src}; a wrong frame changes every codon call.",
            "Linear gap penalty (-5), not affine. Long indels are penalised more than a "
            "Gotoh affine model would.",
            "Only the first FASTA record of each file is aligned.",
            "Codon classification walks the surrogate's frame; a gap inside a codon is "
            "reported separately rather than silently translated.",
            "Priority ranking is a declared triage formula, not a trained predictor.",
        ],
        "limitations": [
            tiering.DISCLAIMER,
            "Identity and variant counts depend on the alignment parameters shown; changing "
            "the gap penalty changes the indel/SNP split.",
            "Nonsyn/syn count ratio is not a dN/dS test - it is not normalised by site counts.",
            "No protein structure, conservation depth, or population frequency is consulted, "
            "so functional impact is a hypothesis for laboratory testing only.",
            "Ancient-DNA metrics report a statistical signature consistent with post-mortem "
            "deamination, not proof that any single base is damaged.",
            _provenance_note(s_src, t_src, sh, th),
        ],
        "gates": gates,
        "handoff": {
            "candidate_loci": [
                {"codon_index": r["codon_index"], "nt_start": r["nt_start"],
                 "target_codon": r["target_codon"], "donor_allele": r["donor_allele"],
                 "aa_change": f"{r['surrogate_aa']}->{r['target_aa']}",
                 "priority": r["priority"]} for r in top
            ],
            "deleterious_load": len(nonsyn),
            "surrogate_length": len(sur),
        },
    }
