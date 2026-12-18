"""Our own implementations must be checked against somebody else's.

The sheet names msprime, Biopython, Cas-OFFinder and Doench scoring. We wrote
our own versions so the workbench runs offline with every weight visible -
defensible, but only if the agreement is MEASURED. Until these scripts
existed, the banded aligner was only ever compared against our own naive
matrix, and two implementations of one idea agreeing proves less than one
agreeing with somebody else's.

These tests do not re-run the full cross-checks; those are scripts, and slow.
They pin the things that would quietly rot: that the scripts exist and report
honestly, that the reference tools stay development-only so the server keeps
running without them, and that the claims in the evaluation report are the
ones the code actually makes.
"""
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _read(p):
    f = ROOT / p
    if not f.is_file():
        pytest.fail(f"{p} is missing")
    return f.read_text(encoding="utf-8")


# ------------------------------------------------- the dependency boundary

def test_the_reference_tools_are_development_only():
    """The deployment must keep running if none of them are installed."""
    prod = _read("requirements.txt").lower()
    for pkg in ("msprime", "biopython", "bio"):
        assert pkg not in prod, f"{pkg} leaked into the production requirements"
    dev = _read("requirements-dev.txt").lower()
    assert "msprime" in dev and "biopython" in dev


def test_no_module_the_server_loads_imports_a_reference_tool():
    """A reference tool imported at module level would break the deployment."""
    for py in sorted((ROOT / "features").rglob("feature.py")) + \
              sorted((ROOT / "shared").glob("*.py")) + [ROOT / "server.py"]:
        src = py.read_text(encoding="utf-8")
        for bad in ("import msprime", "from msprime", "import Bio", "from Bio"):
            assert bad not in src, f"{py.name} imports a dev-only tool: {bad}"


# ----------------------------------------------------------- the scripts

@pytest.mark.parametrize("script", ["scripts/validate_population.py",
                                    "scripts/crosscheck_alignment.py"])
def test_the_script_exists_and_parses(script):
    import ast
    ast.parse(_read(script))


@pytest.mark.parametrize("script", ["scripts/validate_population.py",
                                    "scripts/crosscheck_alignment.py"])
def test_a_missing_tool_is_reported_not_silently_passed(script):
    """If the reference tool is absent the check must say NOT PERFORMED, never
    behave as though it had passed."""
    src = _read(script)
    assert "NOT PERFORMED" in src
    assert "requirements-dev.txt" in src
    assert "return 2" in src, "a missing tool should exit non-zero, distinctly"


def test_the_population_script_compares_a_bottleneck_not_a_flat_population():
    """The defect this guards against really happened.

    The first version compared a CONSTANT-size population against the decay
    curve. A population at constant Ne is flat in expectation, so it measured
    sampling noise and would have been reported as a validation.
    """
    src = _read("scripts/validate_population.py")
    assert "add_population_parameters_change" in src, (
        "no bottleneck is simulated, so there is nothing for the decay curve "
        "to be compared against")
    assert "constant-size" in src.lower() or "constant Ne" in src, (
        "the earlier meaningless comparison is not recorded")


def test_the_alignment_script_matches_the_scoring_on_both_sides():
    """Otherwise the comparison is of two scoring schemes, not two algorithms."""
    src = _read("scripts/crosscheck_alignment.py")
    assert "match_score" in src and "open_gap_score" in src
    assert re.search(r"match_score,\s*al\.mismatch_score\s*=\s*2,\s*-3", src)


def test_the_alignment_script_explains_what_a_difference_means():
    """A small disagreement between correct aligners is expected, and a
    reader who is not told that will read it as an error."""
    src = _read("scripts/crosscheck_alignment.py")
    assert "tie" in src.lower() and "gap" in src.lower()
    assert "not a failure" in src.lower() or "is that, not an error" in src.lower()


# --------------------------------------------------------- what is claimed

def test_the_report_records_the_cross_validation_numbers():
    rep = _read("EVAL_REPORT.md")
    assert "msprime" in rep and "Biopython" in rep
    assert "Worst disagreement" in rep
    assert "percentage points" in rep


def test_the_report_records_the_check_that_was_wrong_first_time():
    """A measurement that looks like a validation and is not is the most
    dangerous kind, so replacing one quietly is not acceptable."""
    rep = _read("EVAL_REPORT.md")
    assert "meaningless" in rep.lower()
    assert "constant-size" in rep.lower() or "constant size" in rep.lower()


def test_the_report_says_cas_offinder_was_not_run():
    rep = _read("EVAL_REPORT.md")
    assert "Cas-OFFinder was not run" in rep


def test_the_honest_gaps_section_still_names_every_known_gap():
    rep = _read("EVAL_REPORT.md").lower()
    for gap in ("synthetic", "0.9575", "iupac", "not calibrated",
                "cas-offinder", "marathi"):
        assert gap in rep, f"the honest-gaps section no longer mentions {gap!r}"


def test_the_trophic_ratio_is_never_called_amplification():
    """It is 0.9575 - below 1. Describing it as amplification would be wrong
    in the one direction that flatters us."""
    rep = _read("EVAL_REPORT.md")
    idx = rep.find("0.9575")
    assert idx > 0, "the trophic ratio is no longer recorded"
    nearby = rep[max(0, idx - 400): idx + 400].lower()
    assert "must not be described as amplification" in nearby


# ------------------------------------------------------- on-target honesty

def test_the_on_target_score_says_what_it_is_not_and_what_would_fix_it():
    src = _read("features/crispr/feature.py")
    assert "NOT Doench Rule Set 2" in src
    assert "coefficient tables" in src, "does not say why it cannot be faithful"
    assert "measured cutting efficiency" in src, "does not say what calibration needs"


def test_the_crispr_limitations_carry_the_calibration_gap():
    import server
    body = server.load_feature("crispr").run({"seed": 42})
    joined = " ".join(body["limitations"]).lower()
    assert "not calibrated" in joined
    assert "restates the form" in joined or "form of doench" in joined
