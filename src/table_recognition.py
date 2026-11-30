import json
import pymupdf as fitz
import pytesseract
from PIL import Image
from .models import Block
from .table_detection import detect_tables


def table_to_text(rows):
    return '\n'.join('\t'.join(cell or '' for cell in row) for row in rows)


def get_cells(box_rows, rows):
    boxes = [b for row in box_rows for b in row if b is not None]
    xs = sorted({round(b[k], 1) for b in boxes for k in (0, 2)})
    ys = sorted({round(b[k], 1) for b in boxes for k in (1, 3)})
    xi = {x: i for i, x in enumerate(xs)}
    yi = {y: i for i, y in enumerate(ys)}
    result = []
    for i, row in enumerate(box_rows):
        for j, b in enumerate(row):
            if b is None:
                continue
            left, right = xi[round(b[0], 1)], xi[round(b[2], 1)]
            top, bottom = yi[round(b[1], 1)], yi[round(b[3], 1)]
            result.append(dict(row=top, col=left, rowspan=bottom-top,
                               colspan=right-left, bbox=tuple(b), text=rows[i][j] or ''))
    return result


def recognize_image_table(page, bbox):
    pix = page.get_pixmap(clip=fitz.Rect(bbox), dpi=300, alpha=False, colorspace=fitz.csRGB)
    image = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    data = pytesseract.image_to_data(image, lang='rus+eng', config='--psm 6', output_type=pytesseract.Output.DICT)
    words = [dict(text=t.strip(), x=data['left'][i], y=data['top'][i], w=data['width'][i], h=data['height'][i])
             for i, t in enumerate(data['text']) if t.strip()]
    if not words:
        return [], []
    words.sort(key=lambda w: w['y'])
    tolerance = max(5, sum(w['h'] for w in words) / len(words) * .6)
    groups = []
    for word in words:
        if groups and abs(word['y'] - groups[-1][0]['y']) <= tolerance:
            groups[-1].append(word)
        else:
            groups.append([word])
    rows = []
    for group in groups:
        group.sort(key=lambda w: w['x'])
        row, previous = [], None
        for word in group:
            gap = word['x'] - previous['x'] - previous['w'] if previous else 0
            if row and gap < tolerance * 2:
                row[-1] += ' ' + word['text']
            else:
                row.append(word['text'])
            previous = word
        rows.append(row)
    return rows, words


def recognize_tables(page):
    result = []
    for detected in detect_tables(page):
        native = detected['rows'] is not None
        if native:
            rows = detected['rows']
            cells = get_cells(detected['boxes'], rows)
            words = []
        else:
            rows, words = recognize_image_table(page, detected['bbox'])
            cells = []
        result.append(dict(page_number=page.number+1, type='table', bbox=detected['bbox'],
                           number=detected['number'], title=detected['title'], source=detected['source'],
                           structure_found=native, structure_status='native' if native else 'approximate',
                           row_count=len(rows), col_count=max((len(r) for r in rows), default=0),
                           rows=rows, cells=cells, ocr_words=words, text=table_to_text(rows)))
    return result


def table_provider(page):
    return [Block(type='table', bbox=t['bbox'], text=t['text'], number=t['number'], title=t['title'], source=t['source'])
            for t in recognize_tables(page)]


def save_tables(tables, path):
    with open(path, 'w', encoding='utf-8') as file:
        json.dump(tables, file, ensure_ascii=False, indent=4)