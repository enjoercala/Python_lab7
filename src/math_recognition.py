"""Извлечение формул из текстового слоя PDF.

Формулы сохраняются как JSON Lines: исходный Unicode-текст остаётся точным,
а latex-поле даёт удобное приближение для просмотра и дальнейшей обработки.
Для PDF без текстового слоя отдельная OCR модель формул не используется.
"""
from __future__ import annotations

import re

import pymupdf as fitz

from .models import Block

MATH_CHARS = set("=≠≈≤≥∑∏∫√∞∂∇∈∉⊂⊆∪∩∀∃→↔⇒⇔±×÷·⋅∝∼∥⊥ℝℤℕℚαβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΘΛΠΣΦΩ")
EQUATION_RE = re.compile(r"(?:=|≠|≈|≤|≥|∑|∫|√|→|⇒|±|×|÷|\^|_[{A-Za-z0-9])")

# Some older PDFs use the legacy Symbol font and expose its glyph codes as
# private-use Unicode characters (U+F000 + the original Symbol code).
SYMBOL_FONT_MAP = {
    "\uf02b": "+", "\uf02d": "−", "\uf03d": "=", "\uf0e5": "∑",
    "\uf0f2": "∫", "\uf0b7": "•", "\uf061": "α", "\uf062": "β",
    "\uf067": "γ", "\uf06c": "λ", "\uf06d": "μ", "\uf070": "π",
    "\uf071": "θ", "\uf06a": "φ", "\uf064": "δ", "\uf065": "ε",
    "\uf066": "φ", "\uf077": "ω", "\uf0b1": "±",
}


def _latex_approx(text: str) -> str:
    """Convert common Unicode math characters into readable LaTeX commands."""
    mapping = {
        "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "δ": r"\delta",
        "ε": r"\varepsilon", "θ": r"\theta", "λ": r"\lambda", "μ": r"\mu",
        "π": r"\pi", "σ": r"\sigma", "φ": r"\varphi", "ω": r"\omega",
        "∑": r"\sum", "∏": r"\prod", "∫": r"\int", "√": r"\sqrt{}",
        "∞": r"\infty", "∂": r"\partial", "∇": r"\nabla", "≤": r"\leq",
        "≥": r"\geq", "≠": r"\neq", "≈": r"\approx", "∈": r"\in",
        "∉": r"\notin", "→": r"\to", "↔": r"\leftrightarrow", "⇒": r"\Rightarrow",
        "⇔": r"\Leftrightarrow", "±": r"\pm", "×": r"\times", "÷": r"\div",
        "·": r"\cdot", "⋅": r"\cdot", "ℝ": r"\mathbb{R}", "ℤ": r"\mathbb{Z}",
        "ℕ": r"\mathbb{N}", "ℚ": r"\mathbb{Q}",
    }
    return "".join(mapping.get(char, char) for char in text)


def _decode_symbol_font(text: str, font_name: str) -> str:
    if "symbol" not in font_name.lower():
        return text
    return "".join(SYMBOL_FONT_MAP.get(char, char) for char in text)


def _is_formula(text: str) -> bool:
    stripped = text.strip()
    if not stripped or len(stripped) > 500:
        return False
    # Avoid classifying ordinary prose that mentions a single Greek character.
    symbols = sum(char in MATH_CHARS for char in stripped)
    has_operator = bool(EQUATION_RE.search(stripped))
    compact = len(stripped.split()) <= 18
    has_script = "^" in stripped or "_" in stripped
    return has_operator and compact and (
        symbols >= 1 or has_script or re.search(r"\d\s*=|[A-Za-z]\s*=", stripped)
    )


def recognize_formulas(page: fitz.Page) -> list[Block]:
    """Read equation-like lines from the PDF text layer and return formula blocks."""
    found: list[Block] = []
    data = page.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
    for paragraph in data.get("blocks", []):
        for line in paragraph.get("lines", []):
            spans = [span for span in line.get("spans", []) if span.get("text", "").strip()]
            text = "".join(_decode_symbol_font(span["text"], span.get("font", "")) for span in spans).strip()
            symbol_spans = [span for span in spans if "symbol" in span.get("font", "").lower()]
            italic_spans = [span for span in spans if span.get("flags", 0) & 2]
            formatted_math = len(italic_spans) >= 2 and any(char.isdigit() for char in text)
            if not spans or not (
                _is_formula(text)
                or symbol_spans and any(char in MATH_CHARS for char in text)
                or formatted_math
            ):
                continue
            # Symbol-font operators often follow prose labels such as "суммирования".
            # Keep the mathematical expression itself when a glyph begins the expression.
            if symbol_spans and any(char in "∑∫" for char in text):
                first_math = min((text.find(char) for char in "∑∫" if char in text), default=-1)
                if first_math >= 0:
                    text = text[first_math:].strip()
            rect = fitz.Rect(line["bbox"])
            found.append(Block(
                type="formula", bbox=tuple(rect), text=text,
                source="pdf_text", title=_latex_approx(text),
            ))
    return found
