from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF


def save_pdf_bytes(data: bytes, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return destination


def extract_page_texts(pdf_path: Path) -> list[str]:
    doc = fitz.open(pdf_path)
    texts: list[str] = []
    try:
        for page_index in range(doc.page_count):
            page = doc.load_page(page_index)
            texts.append(page.get_text("text"))
    finally:
        doc.close()
    return texts


def page_count(pdf_path: Path) -> int:
    with fitz.open(pdf_path) as doc:
        return doc.page_count
