"""Tests for scripts/stage_rehearsal.py: live stage rehearsal and hostile inputs."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.stage_rehearsal import run_rehearsal  # noqa: E402


def _run_cli(fasta_a: Path, fasta_b: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            "scripts/stage_rehearsal.py",
            "--fasta-a", str(fasta_a),
            "--fasta-b", str(fasta_b),
            "--delta-temp", "2.5",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_stage_rehearsal_passes_on_real_ensembl_orthologs():
    fa = ROOT / "real_data" / "genomics" / "panthera_tigris_TRPV3_cds.fasta"
    fb = ROOT / "real_data" / "genomics" / "felis_catus_TRPV3_cds.fasta"
    ok, rows, total_ms = run_rehearsal(str(fa), str(fb), delta_temp=2.5, seed=42, replicates=8)
    assert ok is True
    assert total_ms > 0
    assert [r["status"] for r in rows] == ["PASS", "PASS", "PASS", "PASS"]


def test_stage_rehearsal_handles_hostile_inputs_without_tracebacks(tmp_path):
    base_a = (ROOT / "real_data" / "genomics" / "panthera_tigris_TRPV3_cds.fasta").read_text(encoding="utf-8")
    fb_ok = tmp_path / "ok_b.fa"
    fb_ok.write_text(
        (ROOT / "real_data" / "genomics" / "felis_catus_TRPV3_cds.fasta").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    prot = tmp_path / "protein.fa"
    prot.write_text(">prot\nMTEYKLVVVGAGGVGKSALTIQLIQNHFVDEYDPTIEDSYRK\n", encoding="utf-8")

    empty = tmp_path / "empty.fa"
    empty.write_text("", encoding="utf-8")

    hdr_only = tmp_path / "hdr.fa"
    hdr_only.write_text(">header_only\n", encoding="utf-8")

    big = tmp_path / "big.fa"
    big.write_text(">big\n" + ("ATGGCCATTGTAATGGGCCGCTGAAAGGGTGCCCGATAG" * 800) + "\n", encoding="utf-8")

    for bad_file in (prot, empty, hdr_only, big):
        proc = _run_cli(bad_file, fb_ok)
        combined = proc.stdout + proc.stderr
        assert proc.returncode != 0
        assert "Traceback (most recent call last)" not in combined
        assert "REFUSED" in combined

    # Lowercase + CRLF + blank lines must succeed cleanly
    crlf = tmp_path / "crlf.fa"
    lines = [ln.lower() for ln in base_a.splitlines()[1:]]
    crlf.write_bytes((">lower_crlf\r\n\r\n" + "\r\n\r\n".join(lines) + "\r\n").encode("utf-8"))
    proc_ok = _run_cli(crlf, fb_ok)
    assert proc_ok.returncode == 0
    assert "OVERALL          PASS" in proc_ok.stdout
