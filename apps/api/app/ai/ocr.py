"""Spec 0 §4.3, reduced per D07: PDF text layer via PyMuPDF."""
from dataclasses import dataclass


@dataclass
class OcrResult:
    text: str
    pages: list[str]
    engine: str


def ocr_pdf(data: bytes) -> OcrResult:
    import pymupdf
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        pages = [page.get_text() for page in doc]
    text = "".join(f"\n\n=== PAGE {i} ===\n{t}" for i, t in enumerate(pages, 1)).strip()
    return OcrResult(text=text, pages=pages, engine="pdf_text")
