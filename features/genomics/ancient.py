"""
Post-mortem ancient-DNA damage profiling for comparative genomics.

Ancient DNA undergoes predictable cytosine deamination at fragment overhangs,
producing C->T transitions near the 5' end and G->A transitions near the 3' end
whose frequency decays rapidly with distance from each terminus.

Framing rule: this module reports a statistical signature consistent with
post-mortem deamination; it does not prove that any individual base is damaged.
"""

TERMINAL_WINDOW = 10
INTERIOR_MARGIN = 15
CURVE_MAX_DIST = 25
MIN_TERMINAL_EXCESS_RATE = 0.15


def damage_profile(seq_a, seq_b, aligned_cols):
    """Separate likely post-mortem damage from real evolutionary difference.

    C->T at the 5' end and G->A at the 3' end are the deamination signature.
    Their rate should DECAY with distance from each end; a real substitution
    has no such positional preference. Returning the decay curve is what makes
    this a measurement rather than an assertion.
    """
    n_b = len(seq_b)
    if n_b == 0 or not aligned_cols:
        return {
            "ct_5p": 0,
            "ga_3p": 0,
            "decay_ratio": "unknown",
            "reclassified": 0,
            "corrected_identity": "unknown",
            "raw_identity": "unknown",
            "terminal_rate": "unknown",
            "interior_rate": "unknown",
            "pos1_rate": "unknown",
            "decay_curve": [],
            "damage_positions": [],
        }

    opp_by_dist = [0] * CURVE_MAX_DIST
    hit_by_dist = [0] * CURVE_MAX_DIST

    ct_5p = 0
    ga_3p = 0
    opp_5p = 0
    opp_3p = 0

    p1_opp = 0
    p1_hit = 0
    int_opp = 0
    int_hit = 0

    matches = 0
    aligned_non_gap = 0
    terminal_candidates = []

    pos_b = 0
    for cs, ct in aligned_cols:
        if ct == "-":
            continue
        pos_3p = n_b - 1 - pos_b
        if cs != "-":
            aligned_non_gap += 1
            if cs == ct:
                matches += 1

            is_5p_ct = cs == "C" and ct == "T"
            is_3p_ga = cs == "G" and ct == "A"

            # Terminal 10-bp windows (1-based positions 1..10 from each end)
            if pos_b < TERMINAL_WINDOW and cs == "C":
                opp_5p += 1
                if is_5p_ct:
                    ct_5p += 1
                    terminal_candidates.append(
                        {"end": "5p", "dist": pos_b, "target_pos": pos_b + 1, "change": "C->T"}
                    )
            if pos_3p < TERMINAL_WINDOW and cs == "G":
                opp_3p += 1
                if is_3p_ga:
                    ga_3p += 1
                    terminal_candidates.append(
                        {"end": "3p", "dist": pos_3p, "target_pos": pos_b + 1, "change": "G->A"}
                    )

            # Position-1 (exact terminal base at 5' or 3')
            if pos_b == 0 and cs == "C":
                p1_opp += 1
                if is_5p_ct:
                    p1_hit += 1
            if pos_3p == 0 and cs == "G":
                p1_opp += 1
                if is_3p_ga:
                    p1_hit += 1

            # Distance-resolved decay bins (0 = position 1 from nearest end)
            if pos_b < CURVE_MAX_DIST and cs == "C":
                opp_by_dist[pos_b] += 1
                if is_5p_ct:
                    hit_by_dist[pos_b] += 1
            if pos_3p < CURVE_MAX_DIST and cs == "G":
                opp_by_dist[pos_3p] += 1
                if is_3p_ga:
                    hit_by_dist[pos_3p] += 1

            # Interior baseline (strictly outside both 15-bp terminal zones)
            if pos_b >= INTERIOR_MARGIN and pos_3p >= INTERIOR_MARGIN and cs in ("C", "G"):
                int_opp += 1
                if is_5p_ct or is_3p_ga:
                    int_hit += 1

        pos_b += 1

    raw_identity = round(matches / aligned_non_gap * 100.0, 3) if aligned_non_gap else "unknown"
    interior_rate = round(int_hit / int_opp, 4) if int_opp > 0 else "unknown"
    term_opp = opp_5p + opp_3p
    term_hit = ct_5p + ga_3p
    terminal_rate = round(term_hit / term_opp, 4) if term_opp > 0 else "unknown"
    pos1_rate = round(p1_hit / p1_opp, 4) if p1_opp > 0 else "unknown"

    if pos1_rate == "unknown":
        decay_ratio = "unknown"
    elif pos1_rate == 0.0:
        decay_ratio = 0.0
    elif interior_rate == "unknown":
        decay_ratio = "unknown"
    elif interior_rate == 0.0:
        # Pure terminal signal against zero interior transitions; report exact rate ratio over floor
        decay_ratio = round(pos1_rate / 0.01, 2)
    else:
        decay_ratio = round(pos1_rate / interior_rate, 2)

    # Only reclassify terminal C->T / G->A sites when terminal excess clearly exceeds interior
    int_cmp = interior_rate if isinstance(interior_rate, float) else 0.0
    if isinstance(terminal_rate, float) and terminal_rate > int_cmp and terminal_rate >= MIN_TERMINAL_EXCESS_RATE:
        # Deduplicate in case a tiny fragment (<20 bp) overlaps 5' and 3' windows
        seen_pos = set()
        reclass_list = []
        for item in terminal_candidates:
            if item["target_pos"] not in seen_pos:
                seen_pos.add(item["target_pos"])
                reclass_list.append(item)
        reclassified = len(reclass_list)
    else:
        reclass_list = []
        reclassified = 0

    corrected_identity = (
        round((matches + reclassified) / aligned_non_gap * 100.0, 3)
        if aligned_non_gap
        else "unknown"
    )

    decay_curve = []
    for d in range(CURVE_MAX_DIST):
        if opp_by_dist[d] > 0:
            rate_pct = round(hit_by_dist[d] / opp_by_dist[d] * 100.0, 2)
            decay_curve.append([d + 1, rate_pct])

    return {
        "ct_5p": ct_5p,
        "ga_3p": ga_3p,
        "decay_ratio": decay_ratio,
        "reclassified": reclassified,
        "corrected_identity": corrected_identity,
        "raw_identity": raw_identity,
        "terminal_rate": terminal_rate,
        "interior_rate": interior_rate,
        "pos1_rate": pos1_rate,
        "decay_curve": decay_curve,
        "damage_positions": reclass_list,
    }
