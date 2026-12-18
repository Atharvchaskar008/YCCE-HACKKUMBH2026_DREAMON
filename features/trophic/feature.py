"""Annual production flows on paired habitat grids. No standing biomass or census."""
import math


def miami_npp(temp_c, precip_mm):
    """Lieth (1975), g dry matter / m² / year, numerically also tonnes / km² / year."""
    if temp_c in (None, "unknown") or precip_mm in (None, "unknown"):
        return "unknown"
    if not math.isfinite(temp_c) or not math.isfinite(precip_mm) or precip_mm < 0:
        raise ValueError("Expected finite temperature and non-negative annual precipitation")
    return min(3000 / (1 + math.exp(1.315 - 0.119 * temp_c)),
               -3000 * math.expm1(-0.000664 * precip_mm))


def production(cells, threshold, efficiency, share, annual_need):
    """Aggregate (temperature, rain, HSI, km²) over the suitable footprint."""
    plants = prey = area = 0.0
    known = 0
    for temp, rain, hsi, km2 in cells:
        npp = miami_npp(temp, rain)
        if hsi in (None, "unknown") or npp == "unknown":
            continue
        known += 1
        if hsi >= threshold:
            area += km2
            plants += npp * km2
            prey += npp * km2 * hsi * efficiency
    if not known:
        return ("unknown",) * 4
    # Only a fraction of landscape-wide production supports the focal predator.
    return area, plants, prey, prey * efficiency * share / annual_need


def _drop(before, after):
    if before in (0, "unknown") or after == "unknown":
        return "unknown"
    return 100 * (before - after) / before


def _display(value):
    return value if value == "unknown" else round(value, 4)


def compare(baseline, warmed, cfg):
    """Compare matched cells before and after stress without rounding intermediate flows."""
    eff = cfg["transfer_efficiency"]
    share = cfg["predator_share"]
    need = cfg["predator_need_t_year"]
    args = cfg["suitable_threshold"], eff, share, need
    b = production(baseline, *args)
    a = production(warmed, *args)
    drops = [_drop(x, y) for x, y in zip(b, a)]
    ratio = (drops[3] / drops[0] if "unknown" not in (drops[0], drops[3])
             and drops[0] > 0 else "unknown")
    summary = ("Amplification is undefined without area loss and positive baseline capacity."
               if ratio == "unknown" else
               f"Suitable area fell {drops[0]:.2f}%, food-limited capacity changed "
               f"{-drops[3]:+.2f}% ({ratio:.2f}x amplification).")
    citations = [
        {"id": "TR-S1", "kind": "computation", "label": "Miami model (Lieth, 1975)",
         "value": "Lower of temperature and rainfall NPP limits, g dry matter/m²/year",
         "detail": "https://wergosum.com/wp-content/uploads/2014/01/npp_miami.pdf"},
        {"id": "TR-S2", "kind": "assumption", "label": "Transfer per trophic level",
         "value": eff, "detail": "10% default, National Geographic, Energy Flow and the "
         "10% Rule. https://education.nationalgeographic.org/resource/energy-flow-and-10-percent-rule/"},
        {"id": "TR-S3", "kind": "assumption", "label": "Focal predator allocation and demand",
         "value": f"{share:g} of predator production, {need:g} t equivalent/individual/year",
         "detail": "Illustrative inputs for one species within the predator community. "
                   "Demand is in post-transfer dry-matter equivalents, not fresh meat."},
        {"id": "TR-S4", "kind": "computation", "label": "Matched suitable footprint",
         "value": f"HSI >= {args[0]}, +{cfg['warming_c']:g} C, rain {cfg['precip_change_pct']:+g}%",
         "detail": "Sum NPP over suitable cells. Weight each cell by HSI before the first "
                   "transfer. Divide the percentage loss of food-limited K by area loss."},
    ]
    labels = ["Suitable area (km²)", "Plant production (t DM/year)",
              "Prey production (t equivalent/year)", "Food-limited K (individuals)"]
    rows = [[label, _display(x), _display(y), _display(drop)]
            for label, x, y, drop in zip(labels, b, a, drops)]
    metrics = []
    for i, (label, value, unit) in enumerate([
        ("Plant production loss", drops[1], "%"),
        ("Prey production loss", drops[2], "%"),
        ("Food-limited capacity loss", drops[3], "%"),
        ("Suitable area loss", drops[0], "%"),
        ("Food-limited K before stress", b[3], "individuals"),
        ("Food-limited K after stress", a[3], "individuals"),
        ("Transfer efficiency per level", 100 * eff, "%"),
        ("Trophic amplification of habitat loss", ratio, "x"),
    ], 1):
        metrics.append({"id": f"TR-M{i}", "label": label, "value": _display(value),
                        "kind": "count" if i in (5, 6) else "ratio", "unit": unit,
                        "cites": [c["id"] for c in citations]})
    return {
        "title": "Plant production, prey and predator support",
        "headline": summary, "metrics": metrics, "citations": citations,
        "tables": [{"id": "TR-T1", "label": "Food chain under climate stress",
                    "columns": ["Quantity", "Baseline", "Stressed", "Loss (%)"],
                    "rows": rows, "note": summary + " Negative loss means gain."}],
        "charts": [], "gates": [],
        "assumptions": [
            "HSI weights accessible production. Annual dry matter approximates energy flow.",
            f"Both transfers use {eff:g}. The focal predator receives {share:g} of predator "
            f"production and needs {need:g} tonnes equivalent per individual per year.",
        ],
        "limitations": [
            "Predator capacity is a modelled estimate from a published functional form, "
            "not a census and not a prediction.",
            "Miami is a coarse global formula. The 10% transfer default is a textbook rule "
            "of thumb, not a measured value for Central India. Allocation and annual demand "
            "are uncalibrated scenario assumptions.",
            "With fixed transfers, prey and food-limited K have the same percentage change. "
            "Amplification depends on which cells remain suitable and their productivity.",
        ],
        "handoff": {"food_k_baseline": b[3], "food_k_warmed": a[3],
                    "trophic_amplification": _display(ratio)},
    }


def run(payload: dict) -> dict:
    """Use the same scenario and climate provenance as the habitat stage."""
    from features.habitat.feature import scenario

    return scenario(payload)[3]
