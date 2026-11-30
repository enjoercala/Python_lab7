import unittest
import json
from pathlib import Path
from collections import Counter
import pymupdf as fitz
from src.segmentation import classify, FIG, TAB

class SegmentationTests(unittest.TestCase):
    def test_version_is_not_heading(self):
        line = (fitz.Rect(56,150,533,164), '3.11. Соответственно. предпоследней является версия Python 3.10. Данный совет связан с тем,', 13, False, 'ocr')
        self.assertEqual(classify(line, 295), 'text')
    def test_numbered_headings(self):
        for text, kind in [('1. Работа с Python','heading_1'), ('1.2. Установка','heading_2'), ('1.2.3. Настройка','heading_3')]:
            with self.subTest(text=text):
                self.assertEqual(classify((fitz.Rect(60,40,200,53),text,13,False,'ocr'), 295),kind)
    def test_captions(self):
        self.assertEqual(FIG.match('Рис. 2. – Команда установки jupyterlab')[2], 'Команда установки jupyterlab')
        self.assertEqual(TAB.match('Таблица 4. – Методы словарей')[2], 'Методы словарей')
        self.assertEqual(FIG.match('Рис. 7.')[2], '')
    def test_book_output(self):
        path = Path('output/segmentation/pages.json')
        if not path.exists(): self.skipTest('Run demo_segmentation.py for my_book.pdf first')
        pages = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual([p['page_number'] for p in pages], list(range(1,13)))
        blocks = [b for p in pages for b in p['blocks']]
        counts = Counter(b['type'] for b in blocks)
        self.assertEqual(counts['figure'],7)
        self.assertEqual(counts['figure_caption'],7)
        self.assertEqual(counts['table'],11)
        self.assertEqual(counts['table_caption'],11)
        for kind in ('heading_1','heading_2','heading_3'): self.assertGreater(counts[kind],0)
        self.assertEqual(sorted(b['number'] for b in blocks if b['type']=='figure'), list('1234567'))
        for p in pages:
            self.assertTrue((path.parent / f"page_{p['page_number']:02}.png").is_file())
            for b in p['blocks']:
                x0,y0,x1,y1=b['bbox_px']
                self.assertTrue(0 <= x0 < x1 <= p['width'] and 0 <= y0 < y1 <= p['height'], (p['page_number'], b))
        for b in blocks:
            if b['title']: self.assertFalse(b['title'].startswith(('–','—','-')))
            if b['text'].startswith('3.11. Соответственно'): self.assertEqual(b['type'],'text')

if __name__ == '__main__': unittest.main()
