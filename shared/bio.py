"""Shared sequence primitives: FASTA, translation, k-mer anchoring, alignment.

Deterministic. numpy used for the DP inner loops; a pure-python path is kept so
the benchmark can show the indexed/banded speedup honestly.
"""
import numpy as np

COMPLEMENT = str.maketrans("ACGTNacgtn", "TGCANtgcan")

CODON_TABLE = {
    "TTT": "F", "TTC": "F", "TTA": "L", "TTG": "L", "CTT": "L", "CTC": "L",
    "CTA": "L", "CTG": "L", "ATT": "I", "ATC": "I", "ATA": "I", "ATG": "M",
    "GTT": "V", "GTC": "V", "GTA": "V", "GTG": "V", "TCT": "S", "TCC": "S",
    "TCA": "S", "TCG": "S", "CCT": "P", "CCC": "P", "CCA": "P", "CCG": "P",
    "ACT": "T", "ACC": "T", "ACA": "T", "ACG": "T", "GCT": "A", "GCC": "A",
    "GCA": "A", "GCG": "A", "TAT": "Y", "TAC": "Y", "TAA": "*", "TAG": "*",
    "CAT": "H", "CAC": "H", "CAA": "Q", "CAG": "Q", "AAT": "N", "AAC": "N",
    "AAA": "K", "AAG": "K", "GAT": "D", "GAC": "D", "GAA": "E", "GAG": "E",
    "TGT": "C", "TGC": "C", "TGA": "*", "TGG": "W", "CGT": "R", "CGC": "R",
    "CGA": "R", "CGG": "R", "AGT": "S", "AGC": "S", "AGA": "R", "AGG": "R",
    "GGT": "G", "GGC": "G", "GGA": "G", "GGG": "G",
}

# Grantham distance proxy, grouped by physicochemical class. Used only to RANK
# candidate loci for human review, never to assert pathogenicity.
AA_CLASS = {
    "A": "nonpolar", "V": "nonpolar", "L": "nonpolar", "I": "nonpolar",
    "M": "nonpolar", "F": "aromatic", "W": "aromatic", "Y": "aromatic",
    "P": "special", "G": "special", "C": "special",
    "S": "polar", "T": "polar", "N": "polar", "Q": "polar",
    "K": "basic", "R": "basic", "H": "basic", "D": "acidic", "E": "acidic",
    "*": "stop",
}
PURINES = set("AG")


def revcomp(s):
    return s.translate(COMPLEMENT)[::-1]


def parse_fasta(text, max_records=50):
    """Return [(header, seq)]. Raises ValueError on malformed input."""
    if not text or not text.strip():
        raise ValueError("FASTA input is empty")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.lstrip().startswith(">"):
        raise ValueError("FASTA must begin with a '>' header line")
    recs, header, buf = [], None, []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if header is not None:
                recs.append((header, "".join(buf)))
            header, buf = line[1:].strip() or "unnamed", []
            if len(recs) >= max_records:
                raise ValueError(f"more than {max_records} FASTA records; split the file")
        else:
            buf.append(line.upper())
    if header is not None:
        recs.append((header, "".join(buf)))
    out = []
    for h, s in recs:
        if not s:
            raise ValueError(f"record {h!r} has a header but no sequence")
        bad = set(s) - set("ACGTUN-")
        if bad:
            raise ValueError(
                f"record {h!r} contains non-nucleotide characters: {''.join(sorted(bad))[:12]}. "
                "This engine aligns nucleotides; protein FASTA is not accepted.")
        out.append((h, s.replace("U", "T").replace("-", "")))
    return out


# The vertebrate mitochondrial genetic code (NCBI translation table 2).
#
# This is not an optional nicety for this project. Ancient and museum DNA is
# overwhelmingly mitochondrial, because a cell carries hundreds of copies of
# the mitochondrial genome against two of the nuclear one, so it is what
# survives in a thylacine pelt or a mammoth bone. Translating such a sequence
# with the nuclear code produces a protein littered with stop codons - every
# TGA reads as a stop instead of tryptophan - and the sequence looks like
# nonsense when it is perfectly intact.
#
# Four codons differ from the nuclear table:
#   TGA  stop -> W (tryptophan)
#   ATA  I    -> M (methionine)
#   AGA  R    -> stop
#   AGG  R    -> stop
MITO_VERTEBRATE_TABLE = dict(CODON_TABLE)
MITO_VERTEBRATE_TABLE.update({"TGA": "W", "ATA": "M", "AGA": "*", "AGG": "*"})

GENETIC_CODES = {
    "standard": CODON_TABLE,
    "vertebrate_mitochondrial": MITO_VERTEBRATE_TABLE,
}


def genetic_code(name):
    """Look a code up by name, refusing an unknown one rather than guessing.

    Falling back to the standard table on a typo would silently mistranslate a
    mitochondrial gene, which is exactly the failure this exists to prevent.
    """
    try:
        return GENETIC_CODES[name]
    except KeyError:
        raise ValueError(
            f"unknown genetic code {name!r}; available: {sorted(GENETIC_CODES)}"
        ) from None


def translate(seq, frame=0, code="standard"):
    """Translate in one frame. `code` defaults to the standard nuclear table,
    so every existing caller is unaffected."""
    table = code if isinstance(code, dict) else genetic_code(code)
    out = []
    for i in range(frame, len(seq) - 2, 3):
        out.append(table.get(seq[i:i + 3], "X"))
    return "".join(out)


def longest_orf(seq, code="standard"):
    """Best (frame, start_nt, protein) across 6 frames. Ties break on lowest frame.

    `code` must match the sequence: searching a mitochondrial gene with the
    nuclear table finds a short spurious reading frame, because every TGA
    reads as a stop and chops the real frame into fragments.
    """
    best = (0, 0, "")
    for strand, s in (("+", seq), ("-", revcomp(seq))):
        for frame in range(3):
            prot = translate(s, frame, code=code)
            cur, start = [], None
            for i, aa in enumerate(prot):
                if aa == "M" and start is None:
                    start, cur = i, ["M"]
                elif start is not None:
                    if aa == "*":
                        if len(cur) > len(best[2]):
                            best = (frame, frame + start * 3, "".join(cur))
                        start, cur = None, []
                    else:
                        cur.append(aa)
            if start is not None and len(cur) > len(best[2]):
                best = (frame, frame + start * 3, "".join(cur))
    return best


# ----------------------------------------------------------- k-mer anchoring
def kmer_index(seq, k):
    idx = {}
    for i in range(len(seq) - k + 1):
        idx.setdefault(seq[i:i + k], []).append(i)
    return idx


def minimizer_anchors(a, b, k=12, cap=200000):
    """Shared k-mers -> dominant diagonal (i - j) and anchor count."""
    idx = kmer_index(b, k)
    diag = {}
    hits = 0
    for i in range(len(a) - k + 1):
        for j in idx.get(a[i:i + k], ()):
            diag[i - j] = diag.get(i - j, 0) + 1
            hits += 1
            if hits > cap:
                break
        if hits > cap:
            break
    if not diag:
        return 0, 0, {}
    dom = max(diag, key=lambda d: (diag[d], -abs(d)))
    return dom, hits, diag


# --------------------------------------------------------------- alignment
MATCH, MISMATCH, GAP = 2, -3, -5


def naive_nw(a, b):
    """Full Needleman-Wunsch. O(n*m) time AND memory. Benchmark reference path."""
    n, m = len(a), len(b)
    score = np.zeros((n + 1, m + 1), dtype=np.int32)
    score[:, 0] = np.arange(n + 1) * GAP
    score[0, :] = np.arange(m + 1) * GAP
    ptr = np.zeros((n + 1, m + 1), dtype=np.int8)
    ptr[:, 0], ptr[0, :] = 1, 2
    av = np.frombuffer(a.encode(), dtype=np.uint8)
    bv = np.frombuffer(b.encode(), dtype=np.uint8)
    for i in range(1, n + 1):
        sub = np.where(av[i - 1] == bv, MATCH, MISMATCH)
        row, prev = score[i], score[i - 1]
        for j in range(1, m + 1):
            d = prev[j - 1] + sub[j - 1]
            u = prev[j] + GAP
            l = row[j - 1] + GAP
            if d >= u and d >= l:
                row[j], ptr[i, j] = d, 0
            elif u >= l:
                row[j], ptr[i, j] = u, 1
            else:
                row[j], ptr[i, j] = l, 2
    return _traceback_full(a, b, ptr), int(score[n, m])


def _traceback_full(a, b, ptr):
    i, j, A, B = len(a), len(b), [], []
    while i > 0 or j > 0:
        p = ptr[i, j]
        if i > 0 and j > 0 and p == 0:
            A.append(a[i - 1]); B.append(b[j - 1]); i -= 1; j -= 1
        elif i > 0 and p == 1:
            A.append(a[i - 1]); B.append("-"); i -= 1
        else:
            A.append("-"); B.append(b[j - 1]); j -= 1
    return "".join(reversed(A)), "".join(reversed(B))


def banded_nw(a, b, band=64, anchor_diag=0):
    """
    Needleman-Wunsch restricted to a diagonal band around `anchor_diag`.
    Memory is O(n * band) instead of O(n * m) - that is the headline saving.
    """
    n, m = len(a), len(b)
    band = max(8, int(band))
    lo_off, hi_off = -band, band
    width = hi_off - lo_off + 1
    NEG = -(1 << 28)

    sc = np.full((n + 1, width), NEG, dtype=np.int32)
    ptr = np.zeros((n + 1, width), dtype=np.int8)

    def col(i, j):
        """Column index inside the band for absolute (i, j), or None if outside."""
        o = (j - i) + anchor_diag - lo_off
        return o if 0 <= o < width else None

    c0 = col(0, 0)
    if c0 is None:
        raise ValueError("band does not contain the alignment origin; widen the band")
    sc[0, c0] = 0
    for j in range(1, m + 1):
        c = col(0, j)
        if c is None:
            break
        sc[0, c], ptr[0, c] = j * GAP, 2

    for i in range(1, n + 1):
        c = col(i, 0)
        if c is not None:
            sc[i, c], ptr[i, c] = i * GAP, 1
        jlo = max(1, i - anchor_diag + lo_off)
        jhi = min(m, i - anchor_diag + hi_off)
        ai = a[i - 1]
        for j in range(jlo, jhi + 1):
            cj = col(i, j)
            if cj is None:
                continue
            best, d_ptr = NEG, 0
            cd = col(i - 1, j - 1)
            if cd is not None and sc[i - 1, cd] > NEG:
                v = sc[i - 1, cd] + (MATCH if ai == b[j - 1] else MISMATCH)
                if v > best:
                    best, d_ptr = v, 0
            cu = col(i - 1, j)
            if cu is not None and sc[i - 1, cu] > NEG:
                v = sc[i - 1, cu] + GAP
                if v > best:
                    best, d_ptr = v, 1
            cl = col(i, j - 1)
            if cl is not None and sc[i, cl] > NEG:
                v = sc[i, cl] + GAP
                if v > best:
                    best, d_ptr = v, 2
            if best > NEG:
                sc[i, cj], ptr[i, cj] = best, d_ptr

    cend = col(n, m)
    if cend is None or sc[n, cend] <= NEG:
        raise ValueError(
            f"band {band} is too narrow to reach the alignment end "
            f"(length difference {abs(n - m)}); widen the band")

    i, j, A, B = n, m, [], []
    while i > 0 or j > 0:
        c = col(i, j)
        p = ptr[i, c] if c is not None else (1 if i > 0 else 2)
        if i > 0 and j > 0 and p == 0:
            A.append(a[i - 1]); B.append(b[j - 1]); i -= 1; j -= 1
        elif i > 0 and p == 1:
            A.append(a[i - 1]); B.append("-"); i -= 1
        else:
            A.append("-"); B.append(b[j - 1]); j -= 1
    return ("".join(reversed(A)), "".join(reversed(B))), int(sc[n, cend])


def transition(x, y):
    """True for a transition (purine<->purine or pyrimidine<->pyrimidine)."""
    return (x in PURINES) == (y in PURINES)
