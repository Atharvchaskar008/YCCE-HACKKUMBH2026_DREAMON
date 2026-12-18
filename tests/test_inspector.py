"""Tests for Module 1 (Inspector & Illustrative Simulation), Module 2 (Scientific Copilot),
Module 3 (Europe PMC Evidence), Species Catalogue Adapter, and HTTP endpoints.
"""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from features.inspector import feature as inspector  # noqa: E402
from features.inspector import copilot, evidence, species_adapter  # noqa: E402


# --------------------------------------------------------- 1 & 2 & 3: FASTA & stats
def test_valid_fasta_and_exact_nucleotide_statistics():
    fasta = ">seq1 sample_locus\nATGGCC\nAATTGGCCNNRY\n"
    # Combined: ATGGCCAATTGGCCNNRY -> length 18
    # A=3, T=3, G=4, C=4 (AT=6, GC=8, canonical=14), N=2, R=1, Y=1 (ambiguous=4)
    out = inspector.inspect_and_simulate({
        "fasta_text": fasta,
        "input_mode": "fasta",
        "species_id": "vaquita",
        "seed": 42,
    })
    st = out["real_statistics"]
    assert st["sequence_length"] == 18
    assert st["record_count"] == 1
    assert st["counts"]["A"] == 3
    assert st["counts"]["T"] == 3
    assert st["counts"]["G"] == 4
    assert st["counts"]["C"] == 4
    assert st["counts"]["N"] == 2
    assert st["counts"]["other_ambiguous"] == 2
    assert st["counts"]["ambiguous_total"] == 4
    assert st["gc_content_pct"] == pytest.approx(8 / 14 * 100, abs=1e-2)
    assert [p["base"] for p in st["ambiguous_positions_sample"]] == ["N", "N", "R", "Y"]


def test_invalid_fasta_and_protein_sequences_rejected():
    with pytest.raises(ValueError, match="header"):
        inspector.parse_iupac_fasta("ATGCGATCG", input_mode="fasta")
    with pytest.raises(ValueError, match="non-DNA"):
        inspector.parse_iupac_fasta(">prot\nMTEYKLVVVGAGGVGKSALTIQLIQ", input_mode="fasta")
    with pytest.raises(ValueError, match="empty"):
        inspector.parse_iupac_fasta("   ", input_mode="fasta")


def test_illustrative_simulation_clearly_separated_and_deterministic():
    fasta = ">test_locus\n" + ("ATGC" * 90)
    a = inspector.inspect_and_simulate({"fasta_text": fasta, "seed": 20260101})
    b = inspector.inspect_and_simulate({"fasta_text": fasta, "seed": 20260101})
    assert a["illustrative_simulation"]["is_illustrative"] is True
    assert "ILLUSTRATIVE SYNTHETIC" in a["illustrative_simulation"]["banner"]
    assert a["illustrative_simulation"]["summary"] == b["illustrative_simulation"]["summary"]
    assert "viewer_sequence" not in a["assessment_context"]


def test_contract_compatible_run_envelope():
    r = inspector.run({"seed": 42})
    ids = {c["id"] for c in r["citations"]}
    for m in r["metrics"]:
        assert m["cites"]
        for c in m["cites"]:
            assert c in ids


# --------------------------------------------------------- 5 & 6: Copilot & privacy
def test_copilot_strips_raw_dna_and_returns_structured_fallback():
    secret_dna = "ATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCG"
    insp = inspector.inspect_and_simulate({
        "fasta_text": f">test\n{secret_dna}",
        "species_id": "northern-white-rhino",
        "seed": 42,
    })
    ctx = insp["assessment_context"]
    # Inject a simulated leak field to prove sanitize_context_for_ai strips it
    dirty_ctx = {**ctx, "raw_sequence": secret_dna, "nested": {"dna": secret_dna}}
    scrubbed = copilot.sanitize_context_for_ai(dirty_ctx, [])
    serialized = json.dumps(scrubbed)
    assert secret_dna not in serialized
    assert "raw_sequence" not in scrubbed

    for q in copilot.SUGGESTED_QUESTIONS:
        reply = copilot.deterministic_copilot_reply(ctx, q, [])
        assert reply["mode"] == "deterministic-fallback"
        assert reply["privacy_verified"] is True
        assert reply["assessment_summary"]
        assert isinstance(reply["documented_concerns"], list) and reply["documented_concerns"]
        assert isinstance(reply["research_limitations"], list) and reply["research_limitations"]
        assert isinstance(reply["evidence_gaps"], list) and reply["evidence_gaps"]
        assert reply["scientific_references"] == []
        assert "not provide" in reply["scientific_disclaimer"].lower()


# --------------------------------------------------------- 7: Species adapter
def test_species_catalogue_adapter_demo_and_external(tmp_path, monkeypatch):
    demo = species_adapter.load_species_catalogue()
    assert demo["source_mode"] == "temporary-demo-adapter"
    assert demo["is_demonstration_data"] is True
    assert len(demo["species"]) >= 3

    fake_cat = tmp_path / "species_catalogue.json"
    fake_cat.write_text(json.dumps([
        {
            "id": "custom-species",
            "common_name": "Custom Test Species",
            "scientific_name": "Testus customus",
            "iucn_status": "Endangered",
            "surviving_founders": 14,
            "closest_surrogate": "Testus relatus",
        }
    ]), encoding="utf-8")
    monkeypatch.setattr(species_adapter, "CATALOGUE_CANDIDATE_FILES", (fake_cat,))
    monkeypatch.setattr(species_adapter, "ROOT", tmp_path)
    loaded = species_adapter.load_species_catalogue()
    assert loaded["source_mode"] == "repository-catalogue"
    assert loaded["is_demonstration_data"] is False
    assert loaded["species"][0]["id"] == "custom-species"


# --------------------------------------------------------- 8: Evidence & HTTP surface
def test_evidence_never_fabricates_when_offline(monkeypatch):
    def boom(*args, **kwargs):
        raise urllib.error.URLError("offline")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    res = evidence.search_europe_pmc("Phocoena sinus", limit=3)
    assert res["status"] == "unavailable"
    assert res["articles"] == []


@pytest.fixture(scope="module")
def http_server():
    proc = subprocess.Popen(
        [sys.executable, "server.py"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    base = "http://127.0.0.1:8765"
    for _ in range(40):
        try:
            urllib.request.urlopen(base + "/api/features", timeout=1).read()
            break
        except Exception:
            time.sleep(0.25)
    else:
        proc.terminate()
        pytest.skip("server did not start")
    yield base
    proc.terminate()
    proc.wait(timeout=10)


def _post_json(base, path, payload):
    req = urllib.request.Request(
        base + path,
        method="POST",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        return 200, json.loads(urllib.request.urlopen(req, timeout=30).read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_http_inspector_copilot_species_and_export_assets(http_server):
    # Species endpoint
    sp = json.loads(urllib.request.urlopen(http_server + "/api/species").read())
    assert sp["species"]

    # Valid inspect
    code, insp = _post_json(http_server, "/api/inspect", {
        "fasta_text": ">demo_locus\nATGGCCATTGTAATGGGCCGCTGAAAGGGTGCCCGATAGNN",
        "species_id": sp["species"][0]["id"],
        "seed": 42,
    })
    assert code == 200
    assert insp["real_statistics"]["sequence_length"] == 41
    assert insp["real_statistics"]["counts"]["ambiguous_total"] == 2

    # Invalid inspect -> HTTP 400
    bad_code, bad = _post_json(http_server, "/api/inspect", {
        "fasta_text": "NOT_A_FASTA_HEADER\nATGGCC",
        "input_mode": "fasta",
    })
    assert bad_code == 400
    assert bad["code"] == "invalid_input"

    # Copilot endpoint
    c_code, cop = _post_json(http_server, "/api/copilot", {
        "assessment_context": insp["assessment_context"],
        "question": "Explain this simulation.",
        "evidence_articles": [],
    })
    assert c_code == 200
    assert cop["privacy_verified"] is True
    assert cop["assessment_summary"]

    # Frontend inspector module served
    js = urllib.request.urlopen(http_server + "/web/inspector.js").read().decode("utf-8")
    assert "mountInspector" in js
    assert "window.print()" in js
