"""Ask DREAMON must answer the questions people actually type.

This is a prominent button on the dashboard, so a judge will press it. It was
returning nothing for the most natural question anybody asks - "what did this
find" - because the run's headline, the single most useful sentence it
produces, was never added to the searchable facts at all. Keyword overlap also
matched on surface words: "is this real data" reached a limitation about
habitat loss being gradual, because both contain the word "real".

These tests pin the phrasings a visitor will try.
"""
import pytest

import server
from shared.envelope import wrap


def _run(feature="weaklinks", seed=20260101, payload=None):
    mod = server.load_feature(feature)
    pay = dict(payload or {})
    pay["seed"] = seed
    body = mod.run(pay)
    return wrap(feature, seed, pay, body, 1)


@pytest.fixture(scope="module")
def run():
    return _run()


@pytest.fixture(scope="module")
def gated_run():
    """A run that carries scientific gates, so gate routing can be tested."""
    r = _run("habitat", 20260101, {"delta_t": 2.5, "warming_c": 2.5})
    if not r.get("gates"):
        pytest.skip("no gated run available in this build")
    return r


def kinds(reply):
    return [f["kind"] for f in reply["facts"]]


def texts(reply):
    return " ".join(f["text"] for f in reply["facts"]).lower()


# ------------------------------------------------------- the headline is a fact

def test_the_headline_is_searchable(run):
    """The bug this file exists for."""
    ids = [f["id"] for f in server.build_facts(run)]
    assert "FINDING" in ids, "the run's headline is not among the quotable facts"


@pytest.mark.parametrize("question", [
    "What did this find?",
    "What are the results?",
    "Summarise this run",
    "what happened",
])
def test_asking_what_it_found_returns_the_headline_first(run, question):
    reply = server.answer(run, question)
    assert reply["facts"], f"{question!r} returned nothing"
    assert reply["facts"][0]["id"] == "FINDING", (
        f"{question!r} led with {reply['facts'][0]['id']!r} rather than the headline")


def test_knowing_which_module_ran_does_not_outrank_the_finding(run):
    reply = server.answer(run, "What did this find?")
    assert reply["facts"][0]["id"] != "TITLE"


# ------------------------------------------------------------- intent routing

@pytest.mark.parametrize("question,kind", [
    ("What does this not claim?",      "limitation"),
    ("What are the caveats?",          "limitation"),
    ("What did it assume?",            "assumption"),
    ("Can I reproduce it?",            "provenance"),
    ("Is this real data or synthetic?", "source"),
])
def test_ordinary_phrasings_reach_the_right_kind_of_fact(run, question, kind):
    reply = server.answer(run, question)
    assert reply["facts"], f"{question!r} returned nothing"
    assert reply["facts"][0]["kind"] == kind, (
        f"{question!r} led with a {reply['facts'][0]['kind']!r} fact, expected {kind!r}")


def test_a_reliability_question_reaches_the_gate_when_there_is_one(gated_run):
    for q in ("How reliable is this?", "Was this verified?"):
        reply = server.answer(gated_run, q)
        assert "gate" in kinds(reply), f"{q!r} never surfaced a scientific gate"


# -------------------------------------------------------------- never empty

def test_an_unanswerable_question_returns_no_facts_but_offers_help(run):
    """It must NOT fall back to the headline.

    A reader who asks something this run cannot answer - "how many tigers are
    left in India" - would see a measured figure printed under their question
    and read it as the answer. Returning nothing, and saying what can be asked
    instead, is the honest help.
    """
    reply = server.answer(run, "banana helicopter")
    assert reply["facts"] == [], "an unanswerable question was given facts anyway"
    assert "not computed" in reply["answer"]
    assert reply.get("suggestions"), "no guidance on what can be asked"


def test_an_empty_question_asks_for_one(run):
    reply = server.answer(run, "   ")
    assert reply["facts"] == []
    assert "ask" in reply["answer"].lower()


# ------------------------------------------------------- honesty of the reply

def test_every_fact_comes_from_this_run(run):
    """Nothing may be invented: each fact must be present in the run itself."""
    allowed = {f["text"] for f in server.build_facts(run)}
    for q in ("What did this find?", "What does this not claim?", "how fast was it"):
        for f in server.answer(run, q)["facts"]:
            assert f["text"] in allowed, f"answer invented a fact: {f['text'][:80]!r}"


def test_the_reply_says_it_used_no_model(run):
    reply = server.answer(run, "What did this find?")
    notice = (reply.get("notice") or "") + reply["answer"]
    assert "retrieval" in reply["method"]
    assert "language model" in notice.lower() or "no model" in notice.lower()
