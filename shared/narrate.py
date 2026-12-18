"""Plain-English narration of any dreamon.result.v1 envelope.

Design rule that makes this defensible to a reviewer:

    The language model never produces a number.

Every figure shown to a user is computed by the science engines. This module
builds a plain-English briefing out of figures that already exist, optionally
asks Gemini to rewrite that briefing in warmer prose, and then *verifies the
rewrite arithmetically*: every number in the model's output must already appear
in the computed facts. If a single number does not, the rewrite is discarded
and the deterministic text is served instead.

So the narration layer can change the words. It cannot change the science, and
it cannot add a measurement. With no API key, or no network, every lab still
explains itself - the deterministic path is the default, not a degraded mode.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

NARRATION_DISCLAIMER = (
    "Based on this run. See the evidence for details."
)

# ---------------------------------------------------------------------------
# What each lab is for, in ordinary words. Written for a reader with no biology.
# ---------------------------------------------------------------------------

LAB_GUIDE = {
    "pipeline": {
        "title": "The whole chain, one click",
        "question": "Does this rescue plan actually work, start to finish?",
        "plain": (
            "This runs all four stages in order and passes each answer to the next one. "
            "It reads the DNA, checks whether a proposed genetic repair would be safe, works "
            "out where the animals could still physically live under a hotter climate, and "
            "then simulates a century of breeding inside that shrunken habitat."
        ),
        "why": (
            "Genetics tools and habitat tools both exist, but they do not talk to each other. "
            "An animal experiences both at once: bad genes and a shrinking forest. Coupling "
            "them is the point of this project - a plan that looks fine on the DNA alone can "
            "still fail because there is nowhere left to put the animals."
        ),
        "read_as": (
            "Look at the stage ledger: it shows exactly what each stage handed to the next. "
            "If the habitat stage reduces how many animals the land can hold, you will see "
            "the population stage inherit that smaller number."
        ),
    },
    "genomics": {
        "title": "Comparing two versions of the same gene",
        "question": "What is genetically different between the endangered animal and a healthy relative?",
        "plain": (
            "DNA is a four-letter text. This lines up the endangered animal's copy of a gene "
            "against a healthy relative's copy, finds every position where they differ, and "
            "then sorts those differences into the ones that matter and the ones that do not."
        ),
        "why": (
            "Most differences in DNA are silent - the cell builds the exact same protein "
            "anyway. Only a few change the protein, and fewer still break it. Without this "
            "sorting step a team would be staring at thousands of harmless differences and "
            "miss the handful that are doing the damage."
        ),
        "read_as": (
            "High identity means the two animals are close relatives. The ranked list of "
            "protein-changing differences is the shortlist worth a biologist's attention - "
            "it is ordered by how badly each one disturbs the protein."
        ),
    },
    "crispr": {
        "title": "Checking where the molecular scissors might slip",
        "question": "If someone proposed a genetic repair, where else could it cut by mistake?",
        "plain": (
            "CRISPR is a tool that can be aimed at a 20-letter address in the genome. The risk "
            "is that the same 20 letters, or something close enough to fool it, appear "
            "somewhere else too - so it cuts in the wrong place. This reads the whole genome "
            "region and reports every near-match, then scores how dangerous each proposed "
            "guide is."
        ),
        "why": (
            "An off-target cut can disable a gene the animal needs. In a population of a few "
            "dozen individuals there is no margin for that kind of mistake, so the safety "
            "audit has to come before anyone touches a real animal."
        ),
        "read_as": (
            "This is an audit, not an instruction. A guide marked HIGH has a near-match close "
            "enough to be a real hazard and is rejected automatically. Specificity near 1.0 "
            "means nothing similar enough was found in the region that was searched."
        ),
    },
    "population": {
        "title": "A century of breeding, simulated",
        "question": "Which rescue plan leaves the most animals alive in 100 years?",
        "plain": (
            "This starts with a small founder group and simulates generation after generation "
            "of breeding, running several rescue strategies side by side: do nothing, bring in "
            "unrelated animals, choose the breeding pairs carefully, and combinations of those."
        ),
        "why": (
            "When a population is tiny, animals are forced to breed with relatives. Harmful "
            "traits that were rare start doubling up and the young get weaker each generation. "
            "In plain words, the family tree folds in on itself. This measures how fast that "
            "happens and which intervention actually stops it."
        ),
        "read_as": (
            "Compare the extinction percentages between the arms. Heterozygosity (He) is "
            "genetic variety - higher is healthier. Inbreeding (F) is how related the average "
            "animal is to itself - lower is healthier. The same seed always gives the same "
            "answer, so two people can check each other's run."
        ),
    },
    "habitat": {
        "title": "Where the species could still live",
        "question": "Where is the land still suitable, now and after the climate warms?",
        "plain": (
            "A grid is laid over a real landscape. Each cell is scored for how liveable it is "
            "from its temperature, rainfall and elevation. Then the whole grid is scored again "
            "under a hotter, drier climate, and you can see which cells drop out."
        ),
        "why": (
            "Genetics is only half the problem. A perfectly healthy animal still cannot survive "
            "where there is no suitable ground left. How many animals the land can support is "
            "the ceiling on every rescue plan - so it has to be measured, not assumed."
        ),
        "read_as": (
            "Darker cells are better habitat. Hatched cells are unknown, not bad - the "
            "software never reports missing data as a zero. The drop in carrying capacity "
            "between the two maps is the climate penalty."
        ),
    },
    "weaklinks": {
        "title": "The patches holding the network together",
        "question": "Which single patch, if lost, splits the habitat network in two?",
        "plain": (
            "The habitat is treated as a network of connected patches. This finds the ones "
            "that are load-bearing: remove that one patch and the network breaks into pieces "
            "that can no longer reach each other."
        ),
        "why": (
            "Animals need to move between patches to breed, which is what keeps the gene pool "
            "mixed. One lost junction can isolate a whole sub-population and start the "
            "inbreeding problem all over again. These are the patches to protect first."
        ),
        "read_as": (
            "The flagged cells are the chokepoints. Protecting a chokepoint is usually far "
            "cheaper than restoring the connection after it is gone."
        ),
    },
    "corridors": {
        "title": "Reconnecting what was cut apart",
        "question": "What is the cheapest strip of land to restore so two separated forests join up?",
        "plain": (
            "Given two habitat patches that no longer touch, this finds the least-cost route "
            "between them - the strip of ground that is easiest and cheapest to restore so "
            "animals can cross again."
        ),
        "why": (
            "Roads and farmland cut forests into islands. Restoring land is expensive, so "
            "where you restore it matters enormously. The cheapest route that actually "
            "reconnects the network buys the most genetic benefit per rupee."
        ),
        "read_as": (
            "The highlighted path is the proposed corridor. Its cost is relative - it is for "
            "comparing candidate routes against each other, not a construction estimate."
        ),
    },
    "inspector": {
        "title": "Inspect a sequence and ask questions about it",
        "question": "What is in this DNA file, and what do the results mean?",
        "plain": (
            "Upload a DNA file and this measures what is actually in it - length, composition, "
            "how much of it is unreadable - and then lets you ask questions about the "
            "assessment in ordinary language."
        ),
        "why": (
            "Real sequence data is messy. Knowing how much of a file is unreadable before you "
            "draw conclusions from it is basic diligence, and it is the step most demos skip."
        ),
        "read_as": (
            "The composition statistics are exact measurements of your file. Anything labelled "
            "illustrative is a worked example, not a prediction about your species."
        ),
    },
}

GENERIC_GUIDE = {
    "title": "Result",
    "question": "What did this module compute?",
    "plain": "This module computed the figures below from the inputs shown on the form.",
    "why": "Every figure is derived locally and can be traced back to its formula.",
    "read_as": "Open Evidence to see which formula produced each number.",
}


def lab_guide(feature: str) -> dict:
    return LAB_GUIDE.get(feature, GENERIC_GUIDE)


# ---------------------------------------------------------------------------
# Deterministic briefing: built only from figures already in the envelope.
# ---------------------------------------------------------------------------

def _fmt(value, unit: str = "") -> str:
    if value is None:
        return "unknown"
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        txt = f"{value:,.4f}".rstrip("0").rstrip(".")
    else:
        txt = f"{value:,}"
    return f"{txt} {unit}".strip() if unit else txt


def computed_facts(result: dict) -> dict:
    """The only material the narration layer is allowed to speak from."""
    metrics = []
    for m in result.get("metrics") or []:
        if m.get("volatile"):
            continue  # wall-clock timings are not science
        metrics.append({
            "id": m.get("id"),
            "label": m.get("label"),
            "value": _fmt(m.get("value"), m.get("unit") or ""),
            "note": m.get("note") or "",
        })
    gates = [{
        "id": g.get("id"),
        "state": g.get("state"),
        "evidence": g.get("evidence", ""),
    } for g in result.get("gates") or []]

    return {
        "lab": result.get("feature"),
        "lab_title": result.get("title"),
        "computed_headline": result.get("headline"),
        "figures": metrics,
        "checks": gates,
        "assumptions": list(result.get("assumptions") or [])[:6],
        "limitations": list(result.get("limitations") or [])[:6],
    }


def short_report(result: dict) -> str:
    """Describe the measured result without guessing a cause or a missing value."""
    values = {m["id"]: m.get("value") for m in result.get("metrics", []) if "id" in m}
    feature = result.get("feature")

    def numbers(*ids):
        return all(type(values.get(key)) in (int, float) for key in ids)

    def show(key):
        return _fmt(values[key])

    if feature == "genomics" and numbers("GN-M1", "GN-M2"):
        return (f"The DNA samples matched at {show('GN-M1')}% of the positions compared. "
                f"Different letters appeared at {show('GN-M2')} positions. Gaps were counted separately.")
    if feature == "crispr" and numbers("CR-M2", "CR-M3"):
        return (f"The model flagged {show('CR-M3')} of {show('CR-M2')} candidates as high risk. "
                "This check cannot establish safety.")
    if feature == "population" and numbers("PO-M1", "PO-M2"):
        a, b = values["PO-M1"], values["PO-M2"]
        if a == b:
            return f"Both pairing methods gave the same genetic diversity score in this simulation ({show('PO-M1')})."
        better = "Planned" if b > a else "Random"
        return (f"{better} pairing preserved more genetic diversity in this simulation. "
                f"Planned pairing scored {show('PO-M2')} and random pairing scored {show('PO-M1')}.")
    if feature == "pipeline" and numbers("PL-M6", "PL-M7"):
        return (f"In the simulation, the population died out in {show('PL-M6')}% of trials with random pairing "
                f"and {show('PL-M7')}% with planned pairing and rescue. Real outcomes may differ.")
    if feature == "critical_habitat" and numbers("CH-M2", "CH-M3"):
        regions = values["CH-M3"]
        area = "one connected area" if regions == 1 else f"{show('CH-M3')} separate areas"
        if not regions:
            return "The map has no suitable habitat at this setting."
        links = values["CH-M2"]
        risk = ("Blocking one key square would split an area." if links == 1 else
                f"Blocking any of {show('CH-M2')} key squares would split an area." if links else
                "No single square would split an area if blocked.")
        return f"The map shows {area} of suitable habitat. {risk}"
    if feature == "weaklinks" and numbers("WL-M1", "WL-M3", "WL-M4"):
        if values["WL-M3"] != values["WL-M4"]:
            return f"Removing the selected habitat changed the number of separate areas from {show('WL-M3')} to {show('WL-M4')}."
        return (f"The map has {show('WL-M3')} separate habitat areas. "
                f"Blocking any one of the {show('WL-M1')} weak links could split an area."
                if values["WL-M1"] else "No single square would split a habitat area if blocked.")
    if feature == "corridors" and numbers("CO-M1", "CO-M5", "CO-M6"):
        if not values["CO-M1"]:
            return "The model found no suitable route to reconnect the habitat with these settings."
        routes = "one corridor" if values["CO-M1"] == 1 else f"{show('CO-M1')} corridors"
        return (f"The model suggests {routes}. Restoration would change the number of separate "
                f"habitat areas from {show('CO-M5')} to {show('CO-M6')}.")
    if feature == "habitat":
        if result.get("title") == "Food Chain & Carbon" and numbers("HA-M8", "HA-M9", "HA-M14", "HA-M15"):
            return (f"The model estimates the habitat could support {show('HA-M8')} animals before the change "
                    f"and {show('HA-M9')} afterward. Estimated carbon storage was {show('HA-M14')} million "
                    f"tonnes before and {show('HA-M15')} million tonnes afterward.")
        if numbers("HA-M1", "HA-M2", "HA-M3"):
            delta = values["HA-M3"]
            if not delta:
                return f"Total suitable habitat stayed at {show('HA-M1')} km² in the model."
            direction = "increased" if delta > 0 else "decreased"
            return (f"In this model, suitable habitat {direction} by {_fmt(abs(delta))} km², "
                    f"from {show('HA-M1')} to {show('HA-M2')} km².")
    return "There is too little information for a comparison. Check the recorded results."


def deterministic_briefing(result: dict) -> dict:
    """Plain-English briefing with no network and no model. Always available."""
    guide = lab_guide(result.get("feature") or "result")
    lines = [short_report(result)]
    checks = result.get("gates") or []
    if checks:
        passed = sum(g.get("state") == "met" for g in checks)
        lines.append(f"{passed} of {len(checks)} model checks passed.")

    return {
        "mode": "deterministic",
        "mode_label": "Written offline from the computed figures",
        "fallback_reason": "",
        "title": guide["title"],
        "question": guide["question"],
        "what_it_does": guide["plain"],
        "why_it_matters": guide["why"],
        "how_to_read_it": guide["read_as"],
        "briefing": lines,
        "disclaimer": NARRATION_DISCLAIMER,
        "numbers_verified": True,
    }


# ---------------------------------------------------------------------------
# Optional Gemini rewrite, with arithmetic verification of the output.
# ---------------------------------------------------------------------------

_NUM_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def _numbers_in(text: str) -> set[str]:
    out = set()
    for raw in _NUM_RE.findall(text or ""):
        cleaned = raw.replace(",", "").rstrip(".")
        if cleaned in ("", "-"):
            continue
        try:
            val = float(cleaned)
        except ValueError:
            continue
        out.add(f"{val:.6f}".rstrip("0").rstrip("."))
    return out


def _allowed_numbers(facts: dict) -> set[str]:
    blob = json.dumps(facts)
    allowed = _numbers_in(blob)
    # Counts the narrator may legitimately state about the result itself.
    for n in (len(facts["figures"]), len(facts["checks"]),
              len([c for c in facts["checks"] if c["state"] == "met"]),
              len([c for c in facts["checks"] if c["state"] != "met"])):
        allowed.add(f"{float(n):.6f}".rstrip("0").rstrip("."))
    # Rounded forms of every computed figure, so "98.4%" passes for 98.386%.
    for v in list(allowed):
        try:
            f = float(v)
        except ValueError:
            continue
        for places in (0, 1, 2, 3):
            allowed.add(f"{round(f, places):.6f}".rstrip("0").rstrip("."))
    return allowed


def verify_numbers(text: str, facts: dict) -> tuple[bool, list[str]]:
    """True only if every number in `text` already exists in the computed facts."""
    allowed = _allowed_numbers(facts)
    invented = sorted(n for n in _numbers_in(text) if n not in allowed)
    return (not invented), invented


def _load_api_key() -> tuple[str | None, str]:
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
                if k.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
                    v = v.strip().strip('"').strip("'")
                    if v:
                        return v, "server .env"
        except OSError:
            pass
    return None, "none"


SYSTEM_PROMPT = (
    "You explain a computational conservation-biology result to someone with no biology "
    "training - a policy officer, a journalist, or a judge at a student competition.\n"
    "ABSOLUTE RULES:\n"
    "1. Every number you write MUST already appear in the supplied figures. You may round "
    "a number, but you may NEVER introduce one. Do not estimate, extrapolate or total up.\n"
    "2. If you are unsure of a value, describe it in words instead of giving a figure.\n"
    "3. Never invent a citation, a species, a gene, a paper or a laboratory finding.\n"
    "4. Never give instructions for performing a real genetic edit on a real organism. "
    "This is an audit and planning tool.\n"
    "5. Plain words. Say 'genetic variety' not 'heterozygosity' on first use; if you must "
    "use a technical term, define it in the same sentence. Short sentences. No bullet "
    "fluff, no marketing language, no exclamation marks, no 'exciting' or 'revolutionary'.\n"
    "6. Be honest about limits. If the result carries limitations, state the most "
    "important one plainly.\n"
    "7. You will be given the complete list of numbers you are permitted to write. Any "
    "number outside that list - including one you worked out yourself by adding, "
    "subtracting, averaging or converting units - causes your whole answer to be "
    "discarded. When in doubt, write 'most', 'a small number of' or 'roughly a quarter' "
    "instead of a figure.\n"
    "Return JSON with keys what_it_does, why_it_matters and how_to_read_it (one short sentence each), "
    "and briefing (one or two plain sentences in an array, up to 45 words total). "
    "Lead with the result. Avoid acronyms and Markdown."
)


def narrate(result: dict, timeout: int = 32) -> dict:
    """Plain-English narration. Falls back to the deterministic briefing on any doubt."""
    base = deterministic_briefing(result)
    facts = computed_facts(result)

    api_key, source = _load_api_key()
    if not api_key:
        base["fallback_reason"] = "No GEMINI_API_KEY on the server - served the offline briefing."
        return base

    model = os.environ.get("DREAMON_GEMINI_MODEL", "gemini-3.5-flash")
    guide = lab_guide(facts["lab"])

    # Spelling the permitted numbers out explicitly raises compliance sharply.
    # The check after the call is still the thing that enforces it - this only
    # keeps the model from being rejected for an honest arithmetic habit.
    permitted = sorted(_allowed_numbers(facts), key=lambda x: (len(x), x))
    permitted_txt = ", ".join(p for p in permitted if len(p) <= 12)[:2600]

    endpoint = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={api_key}")

    def _call(extra_instruction: str = ""):
        body = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT + extra_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": (
                f"Laboratory module: {facts['lab_title'] or facts['lab']}\n"
                f"The question this module answers: {guide['question']}\n"
                f"Reference description you may paraphrase: {guide['plain']}\n\n"
                f"COMPUTED RESULT (the only source of fact):\n"
                f"{json.dumps(facts, indent=2)}\n\n"
                f"THE COMPLETE LIST OF NUMBERS YOU MAY WRITE:\n{permitted_txt}\n"
                f"Writing any other number discards your answer."
            )}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        }
        req = urllib.request.Request(
            endpoint, data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return json.loads(payload["candidates"][0]["content"]["parts"][0]["text"])

    attempts, last_invented = [], []
    for attempt in range(2):
        nudge = "" if attempt == 0 else (
            "\nYOUR PREVIOUS ANSWER WAS DISCARDED because it contained these numbers, "
            f"which are not permitted: {', '.join(last_invented[:6])}. Rewrite it using "
            "words instead of those figures."
        )
        try:
            parsed = _call(nudge)
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError,
                IndexError, ValueError, TimeoutError) as exc:
            base["fallback_reason"] = (
                f"The narration service was unreachable ({type(exc).__name__}); "
                "served the offline briefing instead. The figures are unaffected."
            )
            return base

        briefing = [str(x).strip() for x in (parsed.get("briefing") or []) if str(x).strip()]
        what = str(parsed.get("what_it_does") or "").strip()
        why = str(parsed.get("why_it_matters") or "").strip()
        how = str(parsed.get("how_to_read_it") or "").strip()

        ok, invented = verify_numbers(" ".join(briefing + [what, why, how]), facts)
        if len(briefing) > 2 or len(" ".join(briefing).split()) > 45:
            base["fallback_reason"] = "Used the shorter offline summary."
            return base
        if ok and briefing:
            break
        last_invented = invented
        attempts.append(len(invented))
    else:
        base["fallback_reason"] = (
            "The narration was checked against the computed figures and rejected twice "
            f"(it introduced numbers that are not in the result: {', '.join(last_invented[:4])}). "
            "The offline briefing is shown instead - the figures are unaffected."
        )
        return base

    if not briefing:
        base["fallback_reason"] = "The narration came back empty; served the offline briefing."
        return base

    return {
        "mode": "gemini",
        "mode_label": f"Rewritten in plain English by {model} (key held {source}; never in the browser)",
        "fallback_reason": "",
        "title": guide["title"],
        "question": guide["question"],
        "what_it_does": what or guide["plain"],
        "why_it_matters": why or guide["why"],
        "how_to_read_it": how or guide["read_as"],
        "briefing": briefing,
        "disclaimer": NARRATION_DISCLAIMER,
        "numbers_verified": True,
    }
