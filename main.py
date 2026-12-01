"""Запуск OCR-конвейера: python main.py input/my_book.pdf"""
from __future__ import annotations

import argparse
from pathlib import Path

import pymupdf as fitz

from src.export import export_results
from src.math_recognition import recognize_formulas
from src.segmentation import segment_page
from src.visualization import save_preview


def process_pdf(input_path: str | Path, output_dir: str | Path) -> None:
    source = Path(input_path)
    destination = Path(output_dir)
    if not source.is_file():
        raise FileNotFoundError(f"PDF не найден: {source}")
    destination.mkdir(parents=True, exist_ok=True)

    document = fitz.open(source)
    pages = []
    try:
        for page in document:
            data = segment_page(page)
            # Formula blocks stay in the document reading order and JSON page map.
            data.blocks.extend(recognize_formulas(page))
            data.blocks.sort(key=lambda block: (block.bbox[1], block.bbox[0]))
            scale = 150 / 72
            for block in data.blocks:
                block.bbox_px = [round(coord * scale) for coord in block.bbox]
            save_preview(page, data, destination / f"page_{data.page_number:02}.png", dpi=150)
            pages.append(data)
        export_results(document, pages, destination)
    finally:
        document.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Сегментация PDF, OCR текста, таблиц и формул")
    parser.add_argument("pdf", nargs="?", default="input/my_book.pdf", help="входной PDF")
    parser.add_argument("-o", "--output", help="папка результатов; по умолчанию output/<имя PDF>")
    args = parser.parse_args()
    output = Path(args.output) if args.output else Path("output") / Path(args.pdf).stem
    process_pdf(args.pdf, output)
    print(f"Готово. Результаты: {output}")


if __name__ == "__main__":
    main()
