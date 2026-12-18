"""
Build the cached offline fixtures with PLANTED GROUND TRUTH.

These are SYNTHETIC sequences, not downloads. They are generated deterministically
so that the exact answer is known in advance, which is what makes the benchmark
auditable: every planted nonsynonymous substitution and every planted off-target
guide site has a recorded coordinate that the engines must rediscover.

Real FASTA can be uploaded instead at any time - the engines are input-agnostic.
"""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODONS = {
    "A": ["GCT", "GCC", "GCA", "GCG"], "R": ["CGT", "CGC", "CGA", "AGA"],
    "N": ["AAT", "AAC"], "D": ["GAT", "GAC"], "C": ["TGT", "TGC"],
    "Q": ["CAA", "CAG"], "E": ["GAA", "GAG"], "G": ["GGT", "GGC", "GGA", "GGG"],
    "H": ["CAT", "CAC"], "I": ["ATT", "ATC", "ATA"], "L": ["CTT", "CTC", "CTG", "TTA"],
    "K": ["AAA", "AAG"], "M": ["ATG"], "F": ["TTT", "TTC"],
    "P": ["CCT", "CCC", "CCA", "CCG"], "S": ["TCT", "TCC", "AGT", "AGC"],
    "T": ["ACT", "ACC", "ACA", "ACG"], "W": ["TGG"], "Y": ["TAT", "TAC"],
    "V": ["GTT", "GTC", "GTA", "GTG"],
}
AA = list(CODONS)
SYN = {a: c for a, c in CODONS.items() if len(c) > 1}


def wrap(seq, n=60):
    return "\n".join(seq[i:i + n] for i in range(0, len(seq), n))


def build_ortholog_pair(seed=42, n_codons=400, n_nonsyn=12, n_syn=40, n_indel=3):
    """Surrogate (living) vs target (endangered) CDS with planted differences."""
    rng = random.Random(seed)
    prot = ["M"] + [rng.choice(AA) for _ in range(n_codons - 2)] + ["W"]
    sur_codons = [rng.choice(CODONS[a]) for a in prot]

    truth = {"nonsynonymous": [], "synonymous": [], "indels": []}
    tgt_codons = list(sur_codons)
    tgt_prot = list(prot)

    # pick disjoint codon slots so each planted change is unambiguous
    slots = list(range(1, n_codons - 1))
    rng.shuffle(slots)
    ns_slots = sorted(slots[:n_nonsyn])
    sy_slots = sorted(slots[n_nonsyn:n_nonsyn + n_syn])

    # FIXED FUNCTIONAL NONSYNONYMOUS edits: amino acid actually changes
    for i in ns_slots:
        old_aa = prot[i]
        new_aa = rng.choice([a for a in AA if a != old_aa and a != "M"])
        tgt_prot[i] = new_aa
        tgt_codons[i] = CODONS[new_aa][0]
        truth["nonsynonymous"].append({
            "codon_index": i, "nt_start": i * 3,
            "surrogate_codon": sur_codons[i], "target_codon": tgt_codons[i],
            "surrogate_aa": old_aa, "target_aa": new_aa,
            "donor_allele": sur_codons[i],   # healthy allele = the surrogate's
        })

    # NEUTRAL SYNONYMOUS drift: codon changes, amino acid does not
    for i in sy_slots:
        aa = prot[i]
        if aa not in SYN:
            continue
        alts = [c for c in CODONS[aa] if c != sur_codons[i]]
        if not alts:
            continue
        tgt_codons[i] = rng.choice(alts)
        truth["synonymous"].append({
            "codon_index": i, "nt_start": i * 3, "aa": aa,
            "surrogate_codon": sur_codons[i], "target_codon": tgt_codons[i],
        })

    surrogate = "".join(sur_codons)
    target = "".join(tgt_codons)

    # in-frame indels (whole codons, so downstream frame is preserved)
    for k in range(n_indel):
        pos = rng.randrange(60, n_codons - 60) * 3
        if k % 2 == 0:
            ins = rng.choice(CODONS[rng.choice(AA)])
            target = target[:pos] + ins + target[pos:]
            truth["indels"].append({"type": "insertion", "nt_start": pos, "seq": ins, "length": 3})
        else:
            truth["indels"].append({"type": "deletion", "nt_start": pos,
                                    "seq": target[pos:pos + 3], "length": 3})
            target = target[:pos] + target[pos + 3:]

    return surrogate, target, "".join(prot), "".join(tgt_prot), truth


def build_offtarget_genome(seed=42, length=60000, guides=None):
    """Background genome with PLANTED near-matches for named decoy guides."""
    rng = random.Random(seed + 7)
    bases = "ACGT"
    genome = [rng.choice(bases) for _ in range(length)]
    planted = []

    for g in guides:
        name, proto, n_sites, mismatches = g["name"], g["protospacer"], g["sites"], g["mismatches"]
        for s in range(n_sites):
            pos = rng.randrange(1000, length - 1000)
            mm = mismatches[s % len(mismatches)]
            variant = list(proto)
            # mismatches placed in the PAM-distal half (tolerated -> genuinely risky)
            idx = rng.sample(range(0, 12), mm) if mm else []
            for i in idx:
                variant[i] = rng.choice([b for b in bases if b != variant[i]])
            site = "".join(variant) + "AGG"   # NGG PAM
            genome[pos:pos + len(site)] = list(site)
            planted.append({
                "guide": name, "position": pos, "strand": "+",
                "mismatches": mm, "mismatch_offsets": sorted(idx),
                "site": site, "pam": "AGG",
            })
    return "".join(genome), planted


def main():
    sur, tgt, sur_p, tgt_p, truth = build_ortholog_pair()

    gdir = ROOT / "data" / "genomics"
    (gdir / "surrogate_locus.fasta").write_text(
        ">SYNTH_SURROGATE_LOCUS | synthetic living-surrogate CDS | generated, not a download\n"
        + wrap(sur) + "\n", encoding="utf-8")
    (gdir / "target_locus.fasta").write_text(
        ">SYNTH_TARGET_LOCUS | synthetic endangered/extinct-target CDS | generated, not a download\n"
        + wrap(tgt) + "\n", encoding="utf-8")
    truth["meta"] = {
        "provenance": "SYNTHETIC - deterministically generated by scripts/make_fixtures.py seed 42",
        "not_a_download": True,
        "surrogate_len": len(sur), "target_len": len(tgt),
        "surrogate_protein": sur_p, "target_protein": tgt_p,
        "counts": {"nonsynonymous": len(truth["nonsynonymous"]),
                   "synonymous": len(truth["synonymous"]),
                   "indels": len(truth["indels"])},
    }
    (gdir / "ground_truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")

    # ---- CRISPR fixtures: safe guide vs planted high-off-target decoys ----
    decoys = [
        {"name": "DECOY_HIGH_OFFTARGET_1", "protospacer": "GACCTGGTACCAGTTGCGAT",
         "sites": 6, "mismatches": [1, 2, 2, 3, 3, 4]},
        {"name": "DECOY_HIGH_OFFTARGET_2", "protospacer": "TTGCCAAGGTCGATACCGTA",
         "sites": 5, "mismatches": [2, 2, 3, 3, 4]},
    ]
    genome, planted = build_offtarget_genome(guides=decoys)
    cdir = ROOT / "data" / "crispr"
    (cdir / "surrogate_genome.fasta").write_text(
        ">SYNTH_SURROGATE_GENOME | synthetic off-target background | generated, not a download\n"
        + wrap(genome) + "\n", encoding="utf-8")
    (cdir / "planted_offtargets.json").write_text(json.dumps({
        "provenance": "SYNTHETIC - generated by scripts/make_fixtures.py seed 42",
        "genome_length": len(genome),
        "decoy_guides": decoys,
        "planted_sites": planted,
        "audit_requirement": ("the off-target scanner must rediscover every planted site "
                              "at its exact coordinate with the correct mismatch count"),
    }, indent=2), encoding="utf-8")

    print(f"genomics: surrogate {len(sur)} nt, target {len(tgt)} nt, "
          f"{len(truth['nonsynonymous'])} nonsyn / {len(truth['synonymous'])} syn / "
          f"{len(truth['indels'])} indels planted")
    print(f"crispr:   genome {len(genome)} nt, {len(planted)} planted off-target sites "
          f"across {len(decoys)} decoy guides")


if __name__ == "__main__":
    main()
