"""Refresh the offline hg38 phyloP cache. Network access is confined to this script."""
import gzip
import hashlib
import json
import math
import sys
from difflib import SequenceMatcher
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.bio import parse_fasta, revcomp, translate

TRACK = "phyloP241wayBW"
LOCI = {
    "TRPV3": ("chr17", 3510501, 3557812, "NM_145068.4"),
    "MC1R": ("chr16", 89918861, 89920972, "NM_002386.4"),
}


def fetch(chrom, start, end, track=None):
    query = f"genome=hg38;chrom={chrom};start={start};end={end}"
    route = "sequence?" + query if not track else "track?" + query + ";track=" + track
    req = Request("https://api.genome.ucsc.edu/getData/" + route,
                  headers={"Accept-Encoding": "gzip"})
    with urlopen(req, timeout=90) as response:
        data = response.read()
        if response.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
    result = json.loads(data)
    if (result["genome"], result["chrom"], result["start"], result["end"]) != (
            "hg38", chrom, start, end):
        raise ValueError("Unexpected UCSC interval")
    return result


def projection(protein, reference):
    """Map codons by protein blocks. Never interpolate across a length change."""
    blocks = []
    for op, i, j, a, b in SequenceMatcher(None, protein, reference, autojunk=False).get_opcodes():
        if op == "equal" or (op == "replace" and i > 0 and j < len(protein) and j-i == b-a):
            blocks.append([i, j, a])
    return blocks


def build_locus(gene, chrom, start, end, accession):
    refs = fetch(chrom, start, end, "ncbiRefSeqSelect")
    tx, = [r for r in refs["ncbiRefSeqSelect"] if r["name"] == accession and r["name2"] == gene]
    lo, hi = tx["cdsStart"], tx["cdsEnd"]
    exons = [(max(lo, int(a)), min(hi, int(b))) for a, b in zip(
        tx["exonStarts"].rstrip(",").split(","), tx["exonEnds"].rstrip(",").split(","))
        if int(b) > lo and int(a) < hi]
    seq = fetch(chrom, lo, hi)["dna"].upper()
    if len(seq) != hi - lo:
        raise ValueError("Incomplete reference sequence")
    cds = "".join(seq[a-lo:b-lo] for a, b in exons)
    protein = translate(revcomp(cds) if tx["strand"] == "-" else cds)
    if len(cds) % 3 or not protein.startswith("M") or not protein.endswith("*") or "*" in protein[:-1]:
        raise ValueError(f"Invalid coding frame for {accession}")

    data = fetch(chrom, lo, hi, TRACK)
    rows = data[TRACK]
    if data.get("maxItemsLimit") or data["itemsReturned"] != len(rows):
        raise ValueError("Truncated phyloP response")
    values = {}
    for row in rows:
        if row["chrom"] != chrom or not math.isfinite(row["value"]):
            raise ValueError("Invalid phyloP record")
        for pos in range(row["start"], row["end"]):
            if pos in values:
                raise ValueError("Overlapping phyloP records")
            values[pos] = row["value"]
    # Keys are hg38 exon starts. Index inside each array is the genomic offset.
    scores = {str(a): [values.get(i) for i in range(a, b)] for a, b in exons}
    covered = sum(x is not None for block in scores.values() for x in block)
    if not covered:
        raise ValueError(f"No conservation data for {accession}")
    print(gene, accession, covered, "of", len(cds), "coding bases covered")
    maps = {}
    for path in sorted((ROOT / "real_data/genomics").glob(f"*_{gene}_cds.fasta")):
        sequence = parse_fasta(path.read_text(encoding="utf-8"))[0][1]
        key = hashlib.sha256(sequence.encode("ascii")).hexdigest()
        blocks = projection(translate(sequence), protein)
        print(path.name, sum(j-i for i, j, _ in blocks), "of", len(sequence)//3, "codons mapped")
        maps[key] = {"file": path.name, "blocks": blocks}
    return {"chrom": chrom, "strand": tx["strand"], "transcript": accession,
            "refseq_date": refs["dataTime"], "bigWig": data["bigDataUrl"],
            "scores": scores, "projections": maps}


if __name__ == "__main__":
    cache = {gene: build_locus(gene, *info) for gene, info in LOCI.items()}
    path = ROOT / "real_data/constraint/phyloP241wayBW.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
