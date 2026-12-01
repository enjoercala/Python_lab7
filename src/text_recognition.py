import pymupdf as fitz
import pytesseract
from PIL import Image
from collections import defaultdict

def native_lines(page):
    result = []
    for block in page.get_text('dict', flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines', []):
            spans = [s for s in line['spans'] if s['text'].strip()]
            text = ''.join(s['text'] for s in line['spans']).strip()
            if not spans: continue
            result.append((fitz.Rect(line['bbox']), text, max(s['size'] for s in spans), all(s['flags'] & 16 for s in spans), 'pdf'))
    return result

def ocr_lines(page, rect, dpi=300):
    pix = page.get_pixmap(dpi=dpi, clip=rect, alpha=False)
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    try:
        data = pytesseract.image_to_data(im, lang='rus+eng', config='--psm 3', output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(
            "Для OCR растровых областей установите Tesseract OCR "
            "(macOS: brew install tesseract tesseract-lang)."
        ) from exc
    groups = defaultdict(list)
    for i, t in enumerate(data['text']):
        if t.strip(): groups[(data['block_num'][i], data['par_num'][i], data['line_num'][i])].append(i)
    result = []
    for ids in groups.values():
        x = min(data['left'][i] for i in ids); y = min(data['top'][i] for i in ids)
        r = max(data['left'][i]+data['width'][i] for i in ids); b = max(data['top'][i]+data['height'][i] for i in ids)
        s = 72/dpi
        box = fitz.Rect((pix.x+x)*s,(pix.y+y)*s,(pix.x+r)*s,(pix.y+b)*s)
        result.append((box, ' '.join(data['text'][i] for i in ids), box.height, False, 'ocr'))
    return result
