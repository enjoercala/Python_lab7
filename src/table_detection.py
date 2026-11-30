import re
import pymupdf as fitz
from .text_recognition import native_lines

TABLE_RE = re.compile(r'^(?:Таблица|Продолжение\s+таблицы|Table)\s+№?\s*(\d+(?:\.\d+)*)\s*[.\-–—:]?\s*(.*)$', re.I)


def find_captions(page):
    return [dict(bbox=tuple(rect), number=m[1], title=m[2].strip())
            for rect, text, *_ in native_lines(page)
            if (m := TABLE_RE.match(text))]


def find_caption(bbox, captions):
    return min((c for c in captions
                if -5 <= bbox[1] - c['bbox'][3] <= 45
                and bbox[0] < c['bbox'][2] and bbox[2] > c['bbox'][0]),
               key=lambda c: abs(bbox[1] - c['bbox'][3]), default=None)


def intersects(a, b):
    a, b = fitz.Rect(a), fitz.Rect(b)
    area = min(a.get_area(), b.get_area())
    return area > 0 and (a & b).get_area() / area > .7


def detect_tables(page):
    result = []
    captions = find_captions(page)

    def add_table(bbox, source, table=None):
        bbox = tuple(bbox)
        if any(intersects(bbox, t['bbox']) for t in result):
            return
        cap = find_caption(bbox, captions)
        rows = table.extract() if table is not None else None
        boxes = [list(r.cells) for r in table.rows] if table is not None else None
        result.append(dict(bbox=bbox, source=source, rows=rows, boxes=boxes,
                           number=cap['number'] if cap else None,
                           title=cap['title'] if cap else None))

    for table in page.find_tables(strategy='lines').tables:
        add_table(table.bbox, 'pdf', table)
    for image in page.get_image_info():
        if find_caption(image['bbox'], captions):
            add_table(image['bbox'], 'ocr')
    for cap in captions:
        if any(t['number'] == cap['number'] for t in result):
            continue
        r = fitz.Rect(cap['bbox'])
        next_y = min((c['bbox'][1] for c in captions if c['bbox'][1] > r.y1), default=page.rect.y1)
        clip = fitz.Rect(page.rect.x0, r.y1, page.rect.x1, min(next_y, r.y1 + 300))
        if clip.is_empty:
            continue
        for table in page.find_tables(clip=clip, strategy='text').tables:
            if table.row_count >= 2 and table.col_count >= 2 and find_caption(table.bbox, [cap]):
                add_table(table.bbox, 'pdf_text', table)
    return sorted(result, key=lambda t: (t['bbox'][1], t['bbox'][0]))