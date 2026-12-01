"""Экспорт разметки в JSON и текстовые артефакты лабораторной."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf as fitz

from .models import Block, PageData

TABLE_TYPES = {"table", "table_caption"}
PICTURE_TYPES = {"figure", "figure_caption"}


def _plain_block_text(block: Block, page: fitz.Page) -> str:
    if block.type == "table":
        # Text layer inside the table bbox preserves row/cell content when available.
        return page.get_text("text", clip=fitz.Rect(block.bbox)).strip()
    return block.text.strip()


def _block_json(block: Block, page: fitz.Page) -> dict:
    result = block.__dict__.copy()
    result["bbox"] = list(block.bbox)
    if block.type == "table":
        result["text"] = _plain_block_text(block, page)
    return result


def _ordered(blocks: list[Block]) -> list[Block]:
    return sorted(blocks, key=lambda item: (item.bbox[1], item.bbox[0]))


def _without_whitespace(text: str) -> str:
    return re.sub(r"\s+", "", text, flags=re.UNICODE)


def export_results(pdf: fitz.Document, pages: list[PageData], out_dir: str | Path) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    page_json = []
    normal_pages: list[str] = []
    special_pages: list[str] = []
    formula_records = []

    for data in pages:
        page = pdf[data.page_number - 1]
        normal: list[str] = []
        special: list[str] = []
        for block in _ordered(data.blocks):
            txt = _plain_block_text(block, page)
            if block.type == "formula":
                formula_records.append({
                    "page": data.page_number,
                    "bbox": list(block.bbox),
                    "text_unicode": block.text,
                    "latex_approx": block.title or block.text,
                    "source": block.source,
                })
            if block.type in TABLE_TYPES | PICTURE_TYPES:
                if txt:
                    label = "Таблица" if block.type in TABLE_TYPES else "Рисунок"
                    number = f" {block.number}" if block.number else ""
                    title = f" — {block.title}" if block.title else ""
                    special.append(f"[{label}{number}{title}]\n{txt}" if block.type == "table" else f"{label}{number}{title}")
            elif txt:
                normal.append(txt)
        normal_pages.append(f"Страница {data.page_number}\n" + "\n".join(normal))
        special_pages.append(f"Страница {data.page_number}\n" + "\n\n".join(special))
        page_json.append({
            "page_number": data.page_number,
            "width": data.width,
            "height": data.height,
            "blocks": [_block_json(block, page) for block in _ordered(data.blocks)],
        })

    normal_text = "\n\n".join(normal_pages).rstrip() + "\n"
    special_text = "\n\n".join(special_pages).rstrip() + "\n"
    (out / "text_no_pict_table.txt").write_text(normal_text, encoding="utf-8")
    (out / "pict_и_table.txt").write_text(special_text, encoding="utf-8")
    (out / "cutted_text_no_pict_table.txt").write_text(_without_whitespace(normal_text), encoding="utf-8")
    (out / "cutted_pict_table.txt").write_text(_without_whitespace(special_text), encoding="utf-8")
    (out / "formulas.jsonl").write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in formula_records), encoding="utf-8"
    )
    (out / "pages.json").write_text(json.dumps(page_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
