# Python_lab7

Сервис для сегментации PDF-страниц и экспорта текста, таблиц, рисунков и формул.

## Запуск

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py input/my_book.pdf
python main.py input/math.pdf
```

Для OCR растровых страниц нужен установленный в системе Tesseract OCR с языковыми
данными `rus` и `eng`. Результаты для каждого документа записываются в
`output/<имя PDF>/`: PNG страниц с красными рамками, `pages.json`, четыре
текстовых файла по заданию и `formulas.jsonl`.

## Формат формул

`formulas.jsonl` содержит по одной JSON-записи на формулу. `text_unicode` хранит
извлечённый текст без потери Unicode (в том числе греческие буквы, знаки,
индексы/степени, если они присутствуют в текстовом слое PDF), `latex_approx` —
читаемое приближение с командами LaTeX для распространённых символов, `page` —
номер страницы, `bbox` — координаты фрагмента в пунктах PDF. Например:

```json
{"page":1,"bbox":[72.0,120.0,210.0,140.0],"text_unicode":"α + β = γ","latex_approx":"\\alpha + \\beta = \\gamma","source":"pdf_text"}
```

Распознавание формул сейчас использует текстовый слой PDF. Если формулы в документе
представлены только как изображения, для их полноценного OCR потребуется отдельная
модель распознавания формул.
