"""The live stage test must keep passing, on input nobody chose.

The problem statement's stage test is pass/fail: a judge uploads an unseen
ortholog pair and a warming shock and watches. These tests pin that behaviour so
a later change cannot quietly break it between now and the demonstration.

The hostile cases matter as much as the happy one. A judge can drag any file onto
the page, and a readable refusal is a pass while a traceback is not. These also
guard against a subtler failure: a hostile fixture that trips an earlier check
than the one it is named for looks like coverage and is not.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import stage_rehearsal as sr  # noqa: E402

SEED = 42


# ------------------------------------------------------------------ hostile

def test_every_hostile_input_is_handled_or_refused_readably():
    """No unhandled exception, whatever is thrown at it."""
    checks = sr.hostile_pass(SEED)
    failed = [c for c in checks if c.state == sr.FAIL]
    assert not failed, "hostile inputs that crashed: " + "; ".join(
        f"{c.name} -> {c.detail}" for c in failed)


def test_hostile_suite_covers_the_cases_a_judge_can_actually_produce():
    names = " ".join(n.lower() for n, _ in sr.HOSTILE)
    for needed in ("protein", "empty", "header", "oversized", "lowercase",
                   "ambiguity", "n runs", "mismatched"):
        assert needed in names, f"the hostile suite does not cover {needed!r}"


@pytest.mark.parametrize("name,payload", sr.HOSTILE, ids=[n for n, _ in sr.HOSTILE])
def test_no_hostile_input_raises_an_unexpected_exception(name, payload):
    """ValueError is the designed refusal. Anything else would reach the user."""
    try:
        sr.run_stage("genomics", payload, SEED)
    except ValueError as e:
        msg = str(e)
        assert len(msg) > 12, f"{name}: refusal message is too terse to act on: {msg!r}"
        assert not msg.startswith(("Traceback", "<")), f"{name}: raw error leaked: {msg!r}"
    except Exception as e:  # noqa: BLE001 - this is exactly what we are testing for
        pytest.fail(f"{name} raised {type(e).__name__}, which would reach the user: {e}")


def test_real_sequence_realities_are_handled_not_refused():
    """N runs and Windows line endings appear in real downloads constantly.

    Refusing those would make the tool useless on genuine data, so these two
    must RUN rather than merely fail politely.
    """
    for label in ("N runs (unread stretches)", "Lowercase bases, CRLF, blank lines"):
        payload = dict(next(p for n, p in sr.HOSTILE if n == label))
        result = sr.run_stage("genomics", payload, SEED)
        ident = sr.metric(result, "GN-M1")
        assert isinstance(ident, (int, float)), f"{label} did not produce an identity"


def test_a_fixture_that_is_too_short_cannot_masquerade_as_a_format_test():
    """The trap this file exists to prevent.

    Three fixtures once tripped the 60 nt minimum before reaching the code they
    were named for, so they all reported the same refusal and only looked like
    coverage. Any fixture testing a FORMAT must clear that minimum.
    """
    for label in ("Lowercase bases, CRLF, blank lines", "N runs (unread stretches)"):
        payload = next(p for n, p in sr.HOSTILE if n == label)
        for key in ("surrogate_fasta", "target_fasta"):
            seq = "".join(l for l in payload[key].splitlines()
                          if not l.startswith(">"))
            assert len(seq.strip()) >= 60, (
                f"{label}/{key} is only {len(seq.strip())} nt, so it trips the length "
                "check before testing the format it is named for")


# --------------------------------------------------------- the full sequence

def _pair():
    a = ROOT / "real_data" / "genomics" / "panthera_tigris_TRPV3_cds.fasta"
    b = ROOT / "real_data" / "genomics" / "panthera_leo_TRPV3_cds.fasta"
    if not (a.is_file() and b.is_file()):
        pytest.skip("real ortholog pair not present in this checkout")
    return a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8")


@pytest.mark.slow
def test_the_judges_sequence_passes_end_to_end():
    a, b = _pair()
    genome = ROOT / "real_data" / "crispr" / "panthera_leo_TRPV3_locus.fasta"
    if not genome.is_file():
        pytest.skip("real locus not present in this checkout")
    checks = sr.rehearse(a, b, genome.read_text(encoding="utf-8"),
                         2.5, SEED, generations=50, replicates=5)
    failed = [c for c in checks if c.state == sr.FAIL]
    assert not failed, "stage checks that failed: " + "; ".join(
        f"{c.name} -> {c.detail}" for c in failed)


def test_the_rehearsal_exits_non_zero_when_something_fails():
    """It has to be usable in CI, which means the exit code must mean something."""
    import inspect
    src = inspect.getsource(sr.main)
    assert "return 1 if failed else 0" in src
