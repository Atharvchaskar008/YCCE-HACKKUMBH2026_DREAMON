"""Accept text-based FASTA documents without guessing sequences from prose."""
from io import BytesIO

from .feature import parse_iupac_fasta

MAX_PDF_BYTES = 4 * 1024 * 1024


def read_sequence_pdf(data):
    if not data.startswith(b"%PDF-") or len(data) > MAX_PDF_BYTES:
        raise ValueError("Choose a valid PDF up to 4 MB.")
    from pypdf import PdfReader

    try:
        document = PdfReader(BytesIO(data))
        if document.is_encrypted:
            raise ValueError("Choose a PDF without password protection.")
        if len(document.pages) > 50:
            raise ValueError("Choose a sequence PDF with at most 50 pages.")
        lines = []
        size = 0
        for number, page in enumerate(document.pages, 1):
            text = page.extract_text() or ""
            if not text.strip():
                # Skip only empty pages. A scan could contain part of the record.
                content = page.get_contents()
                if not page.get("/Annots") and (content is None or not content.get_data().strip()):
                    continue
                raise ValueError(f"Page {number} has no selectable DNA text. Choose the original .fasta file or use a reference pair below.")
            size += len(text)
            if size > MAX_PDF_BYTES:
                raise ValueError("The extracted text is too large. Use a smaller sequence file.")
            lines.extend(line.strip() for line in text.splitlines() if line.strip())
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Cannot read this PDF. Try the original FASTA file.") from exc
    if not lines:
        raise ValueError("This PDF is blank. Choose a .fasta file or use a reference pair below.")
    if not lines[0].startswith(">"):
        raise ValueError("No FASTA header found. Use a PDF starting with > and containing only DNA records. Research papers and graphs are for reading.")
    # Reject mixed documents rather than silently dropping captions or bad rows.
    text = "\n".join(lines)
    try:
        parse_iupac_fasta(text)
    except ValueError as exc:
        raise ValueError("This PDF contains incomplete records or extra text. Use a FASTA-only PDF without page numbers or captions.") from exc
    return text
