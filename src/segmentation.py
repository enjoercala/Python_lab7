import re
import warnings
import pymupdf as fitz
from .models import Block, PageData
from .text_recognition import native_lines, ocr_lines

FIG = re.compile(r'^Рис(?:унок|\.)?\s*(\d+)\s*[.\-–—:\s]*(.*)$', re.I)
TAB = re.compile(r'^(?:Таблица|Продолжение\s+таблицы)\s+(\d+)\s*[.\-–—:\s]*(.*)$', re.I)

def coverage(a,b):
    return (a & b).get_area() / max(a.get_area(), 0.001)

def classify(line, center):
    r,t,size,bold,source = line
    if FIG.match(t): return 'figure_caption'
    if TAB.match(t): return 'table_caption'
    # Numbering alone is insufficient: a full-width sentence may start with 3.11.
    short_heading = len(t) <= 80 and r.width < 300
    if short_heading and (bold or source == 'ocr'):
        if re.match(r'^\d+\.\d+\.\d+\.?\s+[А-ЯA-Z]', t): return 'heading_3'
        if re.match(r'^\d+\.\d+\.?\s+[А-ЯA-Z]', t): return 'heading_2'
    if bold and size >= 13 and len(t)<150: return 'heading_1'
    if t in {'Числа','Строка','Список','Словарь','Множество'} and r.width<100: return 'heading_3'
    if (bold or (source=='ocr' and len(t)<45 and r.width<240)) and len(t)<80 and abs((r.x0+r.x1)/2-center)<30:
        return 'heading_3' if t in {'Числа','Строка','Список','Словарь','Множество'} else 'heading_2'
    if source=='ocr' and re.match(r'^\d+\.\s+[А-ЯA-Z]',t) and short_heading: return 'heading_1'
    return 'text'

def default_tables(page):
    return [Block('table',tuple(t.bbox),source='table_preview') for t in page.find_tables().tables]

def segment_page(page, dpi=150, table_provider=None):
    lines = native_lines(page)
    tables = (table_provider or default_tables)(page)
    images = [fitz.Rect(i['bbox']) for i in page.get_image_info()]
    figures=[]
    # First recover text-only raster regions; nested composite images are skipped
    # if native text covers them or a smaller embedded illustration is present.
    candidates=[]
    for r in images:
        if any(coverage(r,fitz.Rect(t.bbox))>.8 for t in tables): continue
        if any(s!=r and coverage(s,r)>.95 for s in images): continue
        above=[l for l in lines if  -3 <= r.y0-l[0].y1 <= 40 and TAB.match(l[1])]
        below=[l for l in lines if -3 <= l[0].y0-r.y1 <= 35 and FIG.match(l[1])]
        if above and not below:
            tables.append(Block('table',tuple(r),source='table_preview')); continue
        if below: candidates.append(r); continue
        existing=[l for l in lines if coverage(l[0],r)>.6]
        if len(existing)>=3: continue
        # Large or full-width images without a known caption may contain text.
        if r.width>page.rect.width*.78:
            try:
                recovered = ocr_lines(page,r)
            except RuntimeError as exc:
                warnings.warn(f"OCR raster area skipped: {exc}", RuntimeWarning)
                recovered = []
            for l in recovered:
                if not any(coverage(l[0],old[0])>.65 for old in lines): lines.append(l)
        else: candidates.append(r)
    # A caption recovered by OCR can identify a previously unlabelled figure.
    lines.sort(key=lambda l:(l[0].y0,l[0].x0))
    blocks=[]
    center=(min((l[0].x0 for l in lines),default=0)+max((l[0].x1 for l in lines),default=page.rect.width))/2
    for l in lines:
        r,t,_,_,source=l
        if any(coverage(r,fitz.Rect(b.bbox))>.5 for b in tables): continue
        if any(coverage(r,f)>.5 for f in candidates): continue
        kind=classify(l,center)
        if page.number==0 and source=='ocr':
            kind='heading_1' if t=='Анализ данных' else 'heading_2' if t.startswith('Часть 1.') else 'text'
        if t=='Содержание': kind='heading_1'
        m=FIG.match(t) if kind=='figure_caption' else TAB.match(t) if kind=='table_caption' else None
        if kind in ('text','heading_2') and blocks and blocks[-1].type in ('figure_caption','table_caption'):
            prev=blocks[-1]; pr=fitz.Rect(prev.bbox)
            if r.width<page.rect.width*.55 and r.y0-pr.y1<12 and r.y0>=pr.y0 and not t[0].isdigit() and (abs((r.x0+r.x1)/2-center)<30 or (prev.type=='table_caption' and not prev.title and abs(r.x1-pr.x1)<20)) and (not prev.title or prev.type=='figure_caption' and not prev.text.endswith('.')):
                prev.text+=' '+t; prev.title=((prev.title or '')+' '+t).strip(); prev.bbox=tuple(pr|r); continue
        blocks.append(Block(kind,tuple(r),t,m[1] if m else None,m[2] if m else None,source))
    for r in candidates:
        caps=[b for b in blocks if b.type=='figure_caption' and -5<=b.bbox[1]-r.y1<=45]
        cap=min(caps,key=lambda b:abs(b.bbox[1]-r.y1),default=None)
        figures.append(Block('figure',tuple(r),number=cap.number if cap else None,title=cap.title if cap else None,source='image'))
    for table in tables:
        caps=[b for b in blocks if b.type=='table_caption' and -5<=table.bbox[1]-b.bbox[3]<=35]
        if caps:
            cap=min(caps,key=lambda b:abs(table.bbox[1]-b.bbox[3])); table.number=cap.number; table.title=cap.title
    blocks.extend(tables+figures)
    blocks.sort(key=lambda b:(b.bbox[1],b.bbox[0]))
    scale=dpi/72
    for b in blocks: b.bbox_px=[round(v*scale) for v in b.bbox]
    pix=page.get_pixmap(dpi=dpi)
    return PageData(page.number+1,pix.width,pix.height,blocks)
