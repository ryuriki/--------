from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import fitz

from app.core.utils import shorten_text


@dataclass(slots=True)
class FigureRecord:
    """抽出した図版の情報を一時的に保持するための DTO。"""

    page: int
    image_path: Path
    caption: str
    bbox: tuple[float, float, float, float] | None

    def bbox_as_text(self) -> str | None:
        """SQL 保存用に bbox を文字列へ変換。"""

        if not self.bbox:
            return None
        return ",".join(f"{value:.2f}" for value in self.bbox)


def extract_figures(pdf_path: Path, output_dir: Path, paper_id: int) -> list[FigureRecord]:
    """PyMuPDF のブロック情報を頼りに画像を PNG として切り出す。"""

    output_dir.mkdir(parents=True, exist_ok=True)
    records: list[FigureRecord] = []
    doc = fitz.open(pdf_path)
    try:
        for page_index in range(doc.page_count):
            page = doc.load_page(page_index)
            blocks = page.get_text("dict").get("blocks", [])
            image_blocks = [block for block in blocks if block.get("type") == 1]
            for idx, block in enumerate(image_blocks, start=1):
                xref = block.get("image")
                if xref is None:
                    continue
                pix = fitz.Pixmap(doc, xref)
                if pix.n > 4:
                    pix = fitz.Pixmap(fitz.csRGB, pix)
                file_name = f"{paper_id}_p{page_index + 1}_idx{idx}.png"
                image_path = output_dir / file_name
                pix.save(image_path)
                caption = _nearest_caption(blocks, block)
                bbox = tuple(block.get("bbox", ())) if block.get("bbox") else None
                records.append(
                    FigureRecord(
                        page=page_index + 1,
                        image_path=image_path,
                        caption=caption,
                        bbox=bbox,
                    )
                )
    finally:
        doc.close()
    return records


def _nearest_caption(blocks: Iterable[dict], target_block: dict) -> str:
    """図の直下にあるテキストブロックをキャプションとして選ぶ。"""

    image_bottom = target_block.get("bbox", [0, 0, 0, 0])[3]
    candidates: list[tuple[float, str]] = []
    for block in blocks:
        if block.get("type") != 0:
            continue
        top = block.get("bbox", [0, 0, 0, 0])[1]
        if top < image_bottom:
            continue
        text = " ".join(
            span.get("text", "").strip()
            for line in block.get("lines", [])
            for span in line.get("spans", [])
        ).strip()
        if text:
            candidates.append((top, shorten_text(text, 280)))
    if not candidates:
        return ""
    return min(candidates, key=lambda item: item[0])[1]
