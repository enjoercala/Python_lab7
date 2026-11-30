import argparse,json
from dataclasses import asdict
from pathlib import Path
import pymupdf as fitz
import pytesseract
from src.segmentation import segment_page
from src.visualization import save_preview

def main():
    p=argparse.ArgumentParser(); p.add_argument('pdf'); p.add_argument('--output',default='output/segmentation'); p.add_argument('--tesseract'); p.add_argument('--dpi',type=int,default=150); a=p.parse_args()
    if a.tesseract: pytesseract.pytesseract.tesseract_cmd=a.tesseract
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    result=[]
    with fitz.open(a.pdf) as doc:
        for page in doc:
            data=segment_page(page,a.dpi); result.append(asdict(data)); save_preview(page,data,out/f'page_{data.page_number:02}.png',a.dpi)
            print(f'Page {data.page_number}: {len(data.blocks)} blocks')
    (out/'pages.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__': main()
