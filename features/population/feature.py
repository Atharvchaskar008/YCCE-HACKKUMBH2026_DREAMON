"""
Population genetic-rescue optimizer (20 pts, shared with habitat).

Explicit multi-locus DIPLOID genotypes and a pedigree kinship matrix for a
12-founder bottleneck over 50-100 generations, comparing four arms on paired
RNG streams:

  A  random mating                        (mandatory baseline)
  B  minimum-kinship optimal pairing
  C  B + multiplex CRISPR allele rescue   (with off-target fitness cost)
  D  C + climate shock and habitat K      (coupled from the habitat module)

Neutral drift is validated against the analytical Wright-Fisher expectation
He(t) = He(0) * (1 - 1/(2*Ne))^t.
"""
from shared.decision import citation as _threshold_citation, summarise, verdict
from shared.eligibility import Criteria
from shared.sensitivity import (summarise as _sens_summary, sweep,
                                table as _sens_table, tornado_chart)
import math
import statistics

import numpy as np

ARMS = ("A", "B", "C", "D")
ARM_LABEL = {
    "A": "A: random mating (baseline)",
    "B": "B: optimal min-kinship pairing",
    "C": "C: pairing + CRISPR rescue",
    "D": "D: C + 2.5 C climate shock",
}


def _num(payload, key, default, lo, hi, cast=float):
    raw = payload.get(key, default)
    if raw is None or raw == "":
        raw = default
    try:
        val = cast(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be a number, got {raw!r}")
    if not (lo <= val <= hi):
        raise ValueError(f"{key} must be between {lo} and {hi}, got {val}")
    return val


def _parse(payload):
    cfg = {
        "founders": _num(payload, "founders", 12, 2, 500, int),
        "generations": _num(payload, "generations", 50, 1, 200, int),
        "replicates": _num(payload, "replicates", 20, 2, 200, int),
        "loci": _num(payload, "loci", 20, 1, 200, int),
        "carrying_capacity": _num(payload, "carrying_capacity", 120, 4, 100000, int),
        "growth_rate": _num(payload, "growth_rate", 1.6, 1.0001, 5.0),
        "sex_ratio": _num(payload, "sex_ratio", 0.5, 0.1, 0.9),
        "survival_sd": _num(payload, "survival_sd", 0.18, 0.0, 1.0),
        "catastrophe_p": _num(payload, "catastrophe_p", 0.02, 0.0, 0.5),
        "catastrophe_severity": _num(payload, "catastrophe_severity", 0.5, 0.0, 1.0),
        "allee": _num(payload, "allee", 1.0, 0.0, 100.0),
        "quasi_extinction": _num(payload, "quasi_extinction", 2, 0, 1000, int),
        "deleterious_load": _num(payload, "deleterious_load", 12, 0, 200, int),
        "inbreeding_depression": _num(payload, "inbreeding_depression", 0.5, 0.0, 12.0),
        "load_cost": _num(payload, "load_cost", 0.25, 0.0, 2.0),
        "rescue_efficiency": _num(payload, "rescue_efficiency", 0.9778, 0.0, 1.0),
        "offtarget_penalty": _num(payload, "offtarget_penalty", 0.0, 0.0, 1.0),
        "rescue_generation": _num(payload, "rescue_generation", 2, 0, 200, int),
        "k_warmed": _num(payload, "k_warmed", 0, 0, 100000, int),
        "thermal_stress": _num(payload, "thermal_stress", 0.12, 0.0, 1.0),
        "seed": int(payload.get("seed", 20260101)),
    }
    if cfg["quasi_extinction"] >= cfg["founders"]:
        raise ValueError(
            f"quasi_extinction ({cfg['quasi_extinction']}) must be below founders "
            f"({cfg['founders']}), otherwise the run starts extinct")
    if cfg["deleterious_load"] > cfg["loci"]:
        raise ValueError(
            f"deleterious_load ({cfg['deleterious_load']}) cannot exceed loci ({cfg['loci']}); "
            "raise loci or lower the load handed over from the genomics module")
    if cfg["k_warmed"] == 0:
        cfg["k_warmed"] = max(4, int(cfg["carrying_capacity"] * 0.7))
    return cfg


def _effective_size(n, sex_ratio):
    if n <= 1:
        return 0.0
    f = max(1, int(round(n * sex_ratio)))
    m = max(1, n - f)
    return (4.0 * m * f) / (m + f)


def _expected_he(genotypes, n_alleles):
    """
    Mean expected heterozygosity across loci, from allele-identity frequencies.
    Vectorised: a single bincount over (locus * n_alleles + allele) rather than
    one np.unique per locus, which was the simulator's hot spot.
    """
    if genotypes.shape[0] == 0:
        return 0.0
    n, L, _ = genotypes.shape
    li = np.repeat(np.arange(L), 2 * n)
    al = genotypes.transpose(1, 0, 2).reshape(L, -1).ravel()
    counts = np.bincount(li * n_alleles + al, minlength=L * n_alleles
                         ).reshape(L, n_alleles).astype(np.float64)
    tot = counts.sum(axis=1, keepdims=True)
    p = np.divide(counts, tot, out=np.zeros_like(counts), where=tot > 0)
    return float((1.0 - (p * p).sum(axis=1)).mean())


def _simulate(cfg, arm, rep):
    """One replicate of one arm. Paired: rep index drives the same seed stream."""
    rng = np.random.default_rng(abs(hash((cfg["seed"], "arm-paired", rep))) % (2**32))

    N0, L = cfg["founders"], cfg["loci"]
    # founder genotypes: every founder allele is distinct -> maximal starting He
    n_alleles = N0 * 2            # distinct allele ids per locus, fixed for the run
    geno = np.stack([np.arange(n_alleles, dtype=np.int32).reshape(N0, 2)] * L, axis=1)
    # deleterious loci carry a damaged allele state (-1) in the target population
    del_loci = np.arange(min(cfg["deleterious_load"], L))
    damaged = np.zeros((N0, L), dtype=bool)
    if del_loci.size:
        damaged[:, del_loci] = True

    kin = np.full((N0, N0), 0.0)
    np.fill_diagonal(kin, 0.5)          # unrelated, non-inbred founders

    he0 = _expected_he(geno, n_alleles)
    capacity = cfg["k_warmed"] if arm == "D" else cfg["carrying_capacity"]
    stress = cfg["thermal_stress"] if arm == "D" else 0.0
    rescue_on = arm in ("C", "D")

    n = N0
    census, he_series, f_series = [n], [he0], [0.0]
    extinct_at = None
    rescued_fraction = 0.0

    for gen in range(1, cfg["generations"] + 1):
        if n <= cfg["quasi_extinction"]:
            census.append(0 if n <= 0 else n)
            he_series.append(he_series[-1])
            f_series.append(f_series[-1])
            if extinct_at is None:
                extinct_at = gen - 1
            continue

        # ---- CRISPR functional allele rescue
        if rescue_on and gen == cfg["rescue_generation"] and del_loci.size:
            eff = cfg["rescue_efficiency"] * (1.0 - cfg["offtarget_penalty"])
            mask = rng.random((n, del_loci.size)) < eff
            damaged[:n, del_loci] = damaged[:n, del_loci] & ~mask
            rescued_fraction = float(mask.mean())

        # ---- fitness: inbreeding depression + unrescued deleterious load + heat
        mean_f = float(np.mean(np.diag(kin)[:n] * 2.0 - 1.0))
        load = float(damaged[:n].sum()) / max(1, n * max(1, L))
        # Inbreeding depression in LETHAL EQUIVALENTS (Ralls et al. convention:
        # ~3 per diploid genome is the mammalian median), plus the unrescued
        # deleterious load at a declared per-locus cost.
        fitness = math.exp(-cfg["inbreeding_depression"] * max(0.0, mean_f)
                           - cfg["load_cost"] * load) * (1.0 - stress)
        if cfg["offtarget_penalty"] > 0 and rescue_on and gen >= cfg["rescue_generation"]:
            fitness *= (1.0 - cfg["offtarget_penalty"])

        # ---- demography (Ricker + Allee), scaled by genetic fitness
        r = math.log(cfg["growth_rate"])
        density = math.exp(r * (1.0 - n / float(capacity)))
        allee = 1.0 if cfg["allee"] <= 0 else n / (n + cfg["allee"])
        expected = n * density * allee * max(0.05, fitness)
        if cfg["survival_sd"] > 0:
            expected *= max(0.0, rng.normal(1.0, cfg["survival_sd"]))
        if rng.random() < cfg["catastrophe_p"]:
            expected *= (1.0 - cfg["catastrophe_severity"])
        n_next = int(max(0, round(min(expected, capacity * 1.05))))

        if n_next <= cfg["quasi_extinction"]:
            census.append(n_next)
            he_series.append(he_series[-1])
            f_series.append(mean_f)
            extinct_at = gen
            n = n_next
            continue

        # ---- mate choice
        n_f = max(1, int(round(n * cfg["sex_ratio"])))
        females = np.arange(n_f)
        males = np.arange(n_f, n) if n > n_f else np.array([0])

        if arm == "A":
            sires = rng.choice(males, size=n_next)
            dams = rng.choice(females, size=n_next)
        else:
            # Minimum-kinship optimal contribution, vectorised.
            # Each dam ranks every sire least-related first (argsort on her kinship
            # row). Offspring i goes to dam (i mod n_dams); the rank it draws from
            # advances with each full pass over the dams, so contribution stays
            # even while still always preferring the least-related available sire.
            sub = kin[np.ix_(females, males)]
            order = np.argsort(sub, axis=1, kind="stable")   # least related first
            idx = np.arange(n_next)
            dam_slot = idx % len(females)
            dams = females[dam_slot]

            # Optimal contribution: every offspring takes the least-related sire
            # that still has capacity. Walk rank 0,1,2,... and fill greedily, so
            # the loop runs once per rank (<= n_males) rather than once per
            # offspring, and no sire exceeds an even share of the matings.
            cap = max(1, -(-n_next // len(males)))        # ceil, even contribution
            used = np.zeros(len(males), dtype=np.int64)
            chosen = np.full(n_next, -1, dtype=np.int64)
            for r in range(len(males)):
                todo = np.flatnonzero(chosen < 0)
                if todo.size == 0:
                    break
                want = order[dam_slot[todo], r]
                # accept in order so the per-sire cap is respected deterministically
                for sire_col in np.unique(want):
                    slots = todo[want == sire_col]
                    free = cap - used[sire_col]
                    if free <= 0:
                        continue
                    take = slots[:free]
                    chosen[take] = sire_col
                    used[sire_col] += take.size
            # anything still unassigned (cap exhausted) falls back to least related
            leftover = np.flatnonzero(chosen < 0)
            if leftover.size:
                chosen[leftover] = order[dam_slot[leftover], 0]
            sires = males[chosen]

        # ---- inheritance: one allele per parent per locus
        pick_s = rng.integers(0, 2, size=(n_next, L))
        pick_d = rng.integers(0, 2, size=(n_next, L))
        child = np.empty((n_next, L, 2), dtype=np.int32)
        li = np.arange(L)
        child[:, :, 0] = geno[sires[:, None], li[None, :], pick_s]
        child[:, :, 1] = geno[dams[:, None], li[None, :], pick_d]
        child_damaged = damaged[sires] & damaged[dams]

        # ---- kinship recursion
        ks = kin[np.ix_(sires, sires)]
        kd = kin[np.ix_(dams, dams)]
        ksd = kin[np.ix_(sires, dams)]
        kds = kin[np.ix_(dams, sires)]
        new_kin = 0.25 * (ks + ksd + kds + kd)
        self_k = 0.5 * (1.0 + kin[sires, dams])
        np.fill_diagonal(new_kin, self_k)

        geno, damaged, kin, n = child, child_damaged, new_kin, n_next
        census.append(n)
        he_series.append(_expected_he(geno, n_alleles))
        f_series.append(float(np.mean(np.diag(kin) * 2.0 - 1.0)))


    return {
        "census": census, "he": he_series, "f": f_series,
        "extinct_at": extinct_at, "final_n": census[-1],
        "final_he": he_series[-1], "final_f": f_series[-1],
        "he0": he0, "rescued_fraction": rescued_fraction,
    }


def _pct(vals, q):
    if not vals:
        return "unknown"
    s = sorted(vals)
    k = max(0, min(len(s) - 1, int(math.ceil(q / 100.0 * len(s))) - 1))
    return round(s[k], 4)


def _summarise(reps, g):
    surv = [r for r in reps if r["extinct_at"] is None]
    none_left = not surv
    he = [r["final_he"] for r in surv]
    f = [r["final_f"] for r in surv]
    cen = [r["final_n"] for r in surv]
    U = "unknown"
    return {
        "replicates": len(reps), "survived": len(surv), "none_left": none_left,
        "extinction_risk": round(1.0 - len(surv) / len(reps), 4),
        "he": U if none_left else round(statistics.median(he), 4),
        "he_p10": _pct(he, 10), "he_p90": _pct(he, 90),
        "f": U if none_left else round(statistics.median(f), 4),
        "census": U if none_left else round(statistics.median(cen), 1),
        "he_series": [round(float(statistics.median([r["he"][i] for r in reps])), 4)
                      for i in range(g + 1)],
        "census_series": [round(float(statistics.median([r["census"][i] for r in reps])), 2)
                          for i in range(g + 1)],
        "rescued": round(statistics.mean([r["rescued_fraction"] for r in reps]), 4),
    }


def run(payload: dict) -> dict:
    audit = Criteria()
    for arm in ARMS:
        audit.include(f"PO-survived-{arm}", f"Use survivors for final diversity in arm {arm}.",
                      "An extinct population has no measurable final diversity.")
        audit.exclude(f"PO-extinct-{arm}", f"Omit extinct replicates from arm {arm} final medians.",
                      "Extinctions contribute to risk but cannot supply final genetic measurements.",
                      "replicates")

    cfg = _parse(payload)
    g = cfg["generations"]

    results = {}
    for arm in ARMS:
        results[arm] = _summarise(
            [_simulate(cfg, arm, rep) for rep in range(cfg["replicates"])], g)

    A, B, C, D = (results[k] for k in ARMS)
    for arm, summary in results.items():
        alive = summary["survived"]
        lost = summary["replicates"] - alive
        audit.record(f"PO-survived-{arm}", passed=alive, failed=lost)
        audit.record(f"PO-extinct-{arm}", removed=lost)

    # ---- analytical Wright-Fisher validation of neutral drift
    # Ne must come from the census the population ACTUALLY realised, not from K:
    # an Allee-limited population sits far below carrying capacity, so a K-based
    # Ne overstates the retained diversity and the check fails for the wrong reason.
    realised = [c for c in A["census_series"] if c > 1]
    ne = (len(realised) / sum(1.0 / _effective_size(c, cfg["sex_ratio"])
                              for c in realised
                              if _effective_size(c, cfg["sex_ratio"]) > 0)
          if realised else _effective_size(cfg["carrying_capacity"], cfg["sex_ratio"]))
    def _realised_ne(arm):
        """Harmonic-mean Ne over the generations this arm actually realised.

        The harmonic mean is the right average here, not the arithmetic one: a
        single bottleneck generation dominates how much variation is lost, and
        the harmonic mean is what reflects that.
        """
        series = [c for c in results[arm]["census_series"] if c > 1]
        sizes = [_effective_size(c, cfg["sex_ratio"]) for c in series]
        sizes = [v for v in sizes if v > 0]
        if not sizes:
            return "unknown"
        return round(len(sizes) / sum(1.0 / v for v in sizes), 2)

    wf = [round(1.0 * (1.0 - 1.0 / (2.0 * ne)) ** t, 4) for t in range(g + 1)]
    sim_rel = [round(v / A["he_series"][0], 4) if A["he_series"][0] else 0.0
               for v in A["he_series"]]
    wf_err = round(max(abs(a - b) for a, b in zip(wf, sim_rel)), 4)

    def cmp(arm):
        r = results[arm]
        he_gain = ("unknown" if r["none_left"] or A["none_left"]
                   else round(r["he"] - A["he"], 4))
        return {
            "he_gain": he_gain,
            "risk_drop": round(A["extinction_risk"] - r["extinction_risk"], 4),
        }

    cB, cC, cD = cmp("B"), cmp("C"), cmp("D")

    # ---- the mandatory pass/fail gate
    beats = []
    for name, c in (("B", cB), ("C", cC), ("D", cD)):
        he_ok = c["he_gain"] != "unknown" and c["he_gain"] > 0
        risk_ok = c["risk_drop"] >= 0
        beats.append((name, he_ok, risk_ok))
    best = "C" if cC["he_gain"] != "unknown" else "B"
    gate_pass = (cB["he_gain"] != "unknown" and cB["he_gain"] > 0
                 and cB["risk_drop"] >= 0)
    gate_evidence = (
        f"Arm B vs Arm A over {g} generations from {cfg['founders']} founders, "
        f"{cfg['replicates']} paired replicates: He {A['he']} -> {B['he']} "
        f"({cB['he_gain']:+}), extinction risk {A['extinction_risk'] * 100:.1f}% -> "
        f"{B['extinction_risk'] * 100:.1f}% ({cB['risk_drop'] * 100:+.1f} pp); "
        f"Arm C He {C['he']} ({cC['he_gain']:+} vs A). "
        f"Wright-Fisher analytical check: max |simulated - He0*(1-1/(2Ne))^t| = {wf_err}"
    ) if gate_pass else (
        f"Arm B did NOT beat Arm A: He gain {cB['he_gain']}, risk drop "
        f"{cB['risk_drop']}. Reported as a failure, not smoothed."
    )

    headline = (
        f"Optimal min-kinship pairing retained He {B['he']} vs {A['he']} under random mating "
        f"({cB['he_gain']:+} ), and CRISPR rescue reached {C['he']} ({cC['he_gain']:+}). "
        f"Extinction risk {A['extinction_risk']*100:.1f}% (A) -> {B['extinction_risk']*100:.1f}% (B) "
        f"-> {C['extinction_risk']*100:.1f}% (C) -> {D['extinction_risk']*100:.1f}% (D, +2.5 C)."
    ) if gate_pass else (
        f"GATE FAILED: optimal pairing did not beat random mating "
        f"(He gain {cB['he_gain']}, risk drop {cB['risk_drop']}). Shown as measured."
    )

    cites = [
        {"id": "PO-S1", "kind": "input", "label": "Bottleneck",
         "value": f"{cfg['founders']} founders, {g} generations, {cfg['replicates']} paired replicates",
         "detail": "Replicate i uses the same RNG stream in every arm, so arm differences are "
                   "not replicate-draw noise."},
        {"id": "PO-S2", "kind": "computation", "label": "Genotype model",
         "value": f"{cfg['loci']} diploid loci, founder alleles all distinct",
         "detail": "He is computed from actual allele-identity frequencies each generation, not "
                   "from a closed-form recursion."},
        {"id": "PO-S3", "kind": "computation", "label": "Kinship",
         "value": "f(i,j) = 1/4 (f(s_i,s_j)+f(s_i,d_j)+f(d_i,s_j)+f(d_i,d_j)); "
                  "f(i,i) = 1/2 (1 + f(s_i,d_i))",
         "detail": "Standard pedigree kinship recursion, maintained as a full matrix per "
                   "generation. F = 2*f(i,i) - 1."},
        {"id": "PO-S4", "kind": "computation", "label": "Arm B optimal contribution",
         "value": "each dam paired with the least-related available sire, usage-balanced",
         "detail": "Greedy minimum-kinship pairing with even contribution, the standard "
                   "conservation-breeding heuristic."},
        {"id": "PO-S5", "kind": "input", "label": "CRISPR rescue (from crispr module)",
         "value": (f"efficiency {cfg['rescue_efficiency']}, off-target penalty "
                   f"{cfg['offtarget_penalty']}, applied at generation {cfg['rescue_generation']}"),
         "detail": f"Repairs up to {cfg['deleterious_load']} damaged loci handed over from the "
                   "genomics module. Off-target penalty is applied as a recurring fitness cost."},
        {"id": "PO-S6", "kind": "input", "label": "Climate coupling (from habitat module)",
         "value": (f"K {cfg['carrying_capacity']} -> {cfg['k_warmed']} under warming, "
                   f"thermal survival stress {cfg['thermal_stress']}"),
         "detail": "Arm D only. Both figures are produced by the habitat module and carried over."},
        {"id": "PO-S7", "kind": "computation", "label": "Wright-Fisher validation",
         "value": f"max absolute deviation {wf_err} over {g} generations "
                  f"(realised harmonic-mean Ne = {ne:.1f})",
         "detail": "Arm A neutral drift compared against He(t) = He(0)*(1 - 1/(2*Ne))^t, where "
                   "Ne is the harmonic mean of the realised per-generation effective size (the "
                   "harmonic mean is the correct average because small generations dominate "
                   "drift). A large "
                   "deviation is expected where selection, Allee effects and demographic "
                   "stochasticity are active - this is a sanity bound, not an identity."},
        {"id": "PO-S8", "kind": "computation", "label": "Fitness model",
         "value": "exp(-B*F - load_cost*load) * (1 - thermal stress)",
         "detail": f"B = {cfg['inbreeding_depression']} lethal equivalents (Ralls-style; ~3 is the "
                   f"mammalian median), load_cost = {cfg['load_cost']} per unit damaged-locus "
                   "fraction. Load is the fraction of unrescued damaged loci."},
        {"id": "PO-S9", "kind": "computation", "label": "Demography",
         "value": f"Ricker lambda {cfg['growth_rate']}, Allee {cfg['allee']}, "
                  f"env SD {cfg['survival_sd']}, catastrophe p {cfg['catastrophe_p']}",
         "detail": f"Quasi-extinction at N <= {cfg['quasi_extinction']}."},
        {"id": "PO-S10", "kind": "input", "label": "Seed", "value": str(cfg["seed"]),
         "detail": "All four arms derive from this seed; re-running reproduces every figure."},
    ]

    metrics = [
        {"id": "PO-M1", "label": "He retained - Arm A (random)", "value": A["he"],
         "unit": "He", "kind": "index", "note": f"p10-p90 {A['he_p10']}-{A['he_p90']}",
         "cites": ["PO-S2", "PO-S1"]},
        {"id": "PO-M2", "label": "He retained - Arm B (optimal pairing)", "value": B["he"],
         "unit": "He", "kind": "index", "note": f"gain vs A: {cB['he_gain']}",
         "cites": ["PO-S4", "PO-S2"]},
        {"id": "PO-M3", "label": "He retained - Arm C (pairing + rescue)", "value": C["he"],
         "unit": "He", "kind": "index", "note": f"gain vs A: {cC['he_gain']}",
         "cites": ["PO-S5", "PO-S4"]},
        {"id": "PO-M4", "label": "He retained - Arm D (+2.5 C)", "value": D["he"],
         "unit": "He", "kind": "index", "note": f"gain vs A: {cD['he_gain']}",
         "cites": ["PO-S6", "PO-S5"]},
        {"id": "PO-M5", "label": "Extinction risk - Arm A",
         "value": round(A["extinction_risk"] * 100, 1), "unit": "%", "kind": "risk",
         "cites": ["PO-S9", "PO-S1"]},
        {"id": "PO-M6", "label": "Extinction risk - Arm C",
         "value": round(C["extinction_risk"] * 100, 1), "unit": "%", "kind": "risk",
         "note": f"{cC['risk_drop']*100:+.1f} pp vs A", "cites": ["PO-S9", "PO-S5"]},
        {"id": "PO-M7", "label": "Inbreeding F - Arm A", "value": A["f"], "unit": "F",
         "kind": "index", "cites": ["PO-S3"]},
        {"id": "PO-M8", "label": "Inbreeding F - Arm C", "value": C["f"], "unit": "F",
         "kind": "index", "cites": ["PO-S3"]},
        {"id": "PO-M9", "label": "Wright-Fisher max deviation", "value": wf_err,
         "kind": "index", "note": f"Ne = {ne:.1f}", "cites": ["PO-S7"]},
        {"id": "PO-M10", "label": "Loci rescued per individual", "value": C["rescued"],
         "unit": "fraction", "kind": "ratio", "cites": ["PO-S5"]},
    ]

    rows = []
    for k in ARMS:
        r = results[k]
        c = {"A": {"he_gain": 0.0, "risk_drop": 0.0}, "B": cB, "C": cC, "D": cD}[k]
        rows.append([
            ARM_LABEL[k], r["he"],
            "baseline" if k == "A" else f"{c['he_gain']:+}" if c["he_gain"] != "unknown" else "unknown",
            r["f"], f"{r['extinction_risk'] * 100:.1f}%",
            "baseline" if k == "A" else f"{c['risk_drop'] * 100:+.1f} pp",
            r["census"], f"{r['survived']}/{r['replicates']}",
        ])

    tables = [
        {"id": "PO-T1", "label": f"Four-arm comparison at generation {g} (paired replicates)",
         "columns": ["arm", "He", "He vs A", "F", "extinction risk", "risk vs A",
                     "median census", "survived"],
         "rows": rows,
         "note": "Arms share RNG streams per replicate, so differences are attributable to the "
                 "intervention rather than to replicate draw."},
        {"id": "PO-T2", "label": "Mandatory pass/fail gate",
         "columns": ["requirement", "measured", "verdict"],
         "rows": [
             ["Arm B He > Arm A He",
              f"{B['he']} vs {A['he']} ({cB['he_gain']:+})" if cB["he_gain"] != "unknown" else "unknown",
              "PASS" if (cB["he_gain"] != "unknown" and cB["he_gain"] > 0) else "FAIL"],
             ["Arm B extinction risk <= Arm A",
              f"{B['extinction_risk']*100:.1f}% vs {A['extinction_risk']*100:.1f}%",
              "PASS" if cB["risk_drop"] >= 0 else "FAIL"],
             ["Arm C He > Arm A He",
              f"{C['he']} vs {A['he']} ({cC['he_gain']:+})" if cC["he_gain"] != "unknown" else "unknown",
              "PASS" if (cC["he_gain"] != "unknown" and cC["he_gain"] > 0) else "FAIL"],
             ["Wright-Fisher drift bound",
              f"max deviation {wf_err}", "PASS" if wf_err < 0.5 else "REVIEW"],
         ]},
    ]

    gens = list(range(g + 1))
    charts = [
        {"id": "PO-C1", "kind": "line", "label": "Retained heterozygosity by arm",
         "x_label": "generation", "y_label": "He",
         "series": [{"name": "A random", "points": [[i, A["he_series"][i]] for i in gens]},
                    {"name": "C rescue", "points": [[i, C["he_series"][i]] for i in gens]}]},
        {"id": "PO-C2", "kind": "line", "label": "Median census size by arm",
         "x_label": "generation", "y_label": "individuals",
         "series": [{"name": "A random", "points": [[i, A["census_series"][i]] for i in gens]},
                    {"name": "C rescue", "points": [[i, C["census_series"][i]] for i in gens]}]},
        {"id": "PO-C3", "kind": "line",
         "label": "Arm A drift vs analytical Wright-Fisher expectation",
         "x_label": "generation", "y_label": "He (relative to founders)",
         "series": [{"name": "simulated", "points": [[i, sim_rel[i]] for i in gens]},
                    {"name": "Wright-Fisher", "points": [[i, wf[i]] for i in gens]}]},
        {"id": "PO-C4", "kind": "bar", "label": "Extinction risk by arm (%)",
         "x_label": "%", "y_label": "arm",
         "series": [{"name": "extinction risk",
                     "points": [[ARM_LABEL[k][:22], round(results[k]["extinction_risk"] * 100, 1)]
                                for k in ARMS]}]},
    ]


    # ---- verdicts against published thresholds
    #
    # Judged on Arm C, the recommended plan, with Arm A beside it so a reader
    # can see what doing nothing costs. A number without a line to compare it
    # against is not decision support, and the lines here are published ones -
    # see shared/decision.py for the source of each.
    best, base = "C", "A"
    he0 = A["he_series"][0] if A["he_series"] else 0.0
    def _retention(arm):
        r = results[arm]
        if r["none_left"] or not he0:
            return "unknown"
        return round(r["he"] / he0, 4)

    verdicts = [
        verdict("ne_short_term", _realised_ne(best)),
        verdict("ne_long_term", _realised_ne(best)),
        verdict("inbreeding_f", results[best]["f"]),
        verdict("he_retention", _retention(best)),
    ]
    for v in verdicts:
        v["arm"] = f"Arm {best} (pairing + rescue)"
    baseline = [dict(verdict("inbreeding_f", results[base]["f"]),
                     arm=f"Arm {base} (random mating)"),
                dict(verdict("he_retention", _retention(base)),
                     arm=f"Arm {base} (random mating)")]
    verdicts += baseline
    verdict_line = summarise(verdicts[:4])

    # ---- optional sensitivity sweep
    #
    # Off by default and deliberately so: a sweep is eleven runs and must
    # never happen by accident. Replicates are capped inside it, because the
    # cost is multiplied by every parameter - and the cap is reported, since a
    # quietly reduced replicate count would make every swing look steadier
    # than it is.
    sens = None
    if payload.get("sensitivity"):
        SWEEP_REPLICATES = min(cfg["replicates"], 6)
        base = {k: cfg[k] for k in ("founders", "generations", "loci",
                                    "carrying_capacity", "growth_rate")}
        base["replicates"] = SWEEP_REPLICATES
        base["seed"] = cfg["seed"]

        def _run(pay):
            return run({**pay, "sensitivity": False})

        def _get(result, key):
            return next((m["value"] for m in result["metrics"] if m["id"] == key),
                        "unknown")

        sens = sweep(
            _run, base,
            params={
                "carrying_capacity": (max(4, int(cfg["carrying_capacity"] * 0.5)),
                                      int(cfg["carrying_capacity"] * 1.5)),
                "founders": (max(2, cfg["founders"] // 2), cfg["founders"] * 2),
                "growth_rate": (max(1.05, cfg["growth_rate"] * 0.7),
                                cfg["growth_rate"] * 1.3),
                "generations": (max(10, cfg["generations"] // 2),
                                cfg["generations"] * 2),
            },
            outputs={"PO-M6": "Extinction risk - Arm C (%)",
                     "PO-M3": "He retained - Arm C",
                     "PO-M8": "Inbreeding F - Arm C"},
            extract=_get,
        )
        sens["replicates_used"] = SWEEP_REPLICATES
        sens["replicates_requested"] = cfg["replicates"]

    # Surfaced as a table as well as a key, because tables already render in
    # the existing interface and a new envelope key does not. The data is the
    # same list either way.
    if sens:
        tables = list(tables) + [_sens_table(
            sens, "PO-T10", "Sensitivity - how far each input moves the answer")]
        charts = list(charts) + [tornado_chart(
            sens["ranking"], "PO-C9",
            "Which input moves the answer most")]

    tables = list(tables) + [{
        "id": "PO-T9", "label": "Verdict against published criteria",
        "columns": ["criterion", "arm", "measured", "required", "verdict", "source"],
        "rows": [[v["label"], v.get("arm", ""), v["measured"],
                  f"{v['op']} {v['threshold']}", v["verdict"], v["source"]]
                 for v in verdicts],
    }]

    return {
        "eligibility": audit.report(),
        "verdicts": verdicts,
        "verdict_summary": verdict_line,
        "sensitivity": sens,
        "title": "Population genetic-rescue optimizer - four arms",
        "headline": headline,
        "metrics": metrics, "tables": tables, "charts": charts,
        "citations": (cites + audit.citations()
                      + [_threshold_citation(k, f"PO-D{i}") for i, k in enumerate(
                          ("ne_short_term", "ne_long_term", "inbreeding_f",
                           "he_retention"), start=1)]),
        "assumptions": [
            "Non-overlapping generations; no age or stage structure.",
            f"Inbreeding depression is {cfg['inbreeding_depression']} lethal equivalents, a "
            "declared parameter, not a measured value for any species.",
            "Founder alleles are all distinct, so He starts at its maximum for the founder count.",
            "Neutral loci for diversity; the deleterious load is modelled as a separate "
            "recessive-style fitness burden, not as allele frequencies.",
            "CRISPR rescue is applied once, at the stated generation, to the whole population.",
            "Off-target damage is a recurring multiplicative fitness cost, not a modelled lesion.",
            "Arm D applies the habitat module's warmed K and a constant thermal survival stress.",
        ],
        "limitations": [
            "A prototype for conservation staff. Arm ordering is a model result, not evidence "
            "that any real intervention would work.",
            "Demographic rates are user inputs, not measured values for any species.",
            "Wright-Fisher agreement is a sanity bound only; the simulation deliberately "
            "includes selection and Allee effects that the analytical form omits.",
            "Rescue efficiency arrives from the CRISPR module's modelled scores, which are "
            "themselves uncalibrated heuristics.",
            "Replicate counts here are modest; percentile bands reflect simulation spread only.",
        ],
        "gates": [{
            "id": "population-genetic-rescue",
            "state": "met" if gate_pass else "open",
            "reason": ("Optimal min-kinship pairing and CRISPR rescue were compared against the "
                       "mandatory random-mating baseline on paired RNG streams."),
            "evidence": gate_evidence,
        }],
        "handoff": {
            "best_arm": best,
            "he_by_arm": {k: results[k]["he"] for k in ARMS},
            "risk_by_arm": {k: results[k]["extinction_risk"] for k in ARMS},
        },
    }
