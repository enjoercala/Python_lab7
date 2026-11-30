from dataclasses import dataclass, field

@dataclass
class Block:
    type: str
    bbox: tuple[float, float, float, float]  # PDF points, top-left origin
    text: str = ''
    number: str | None = None
    title: str | None = None
    source: str = 'pdf'
    bbox_px: list[int] = field(default_factory=list)

@dataclass
class PageData:
    page_number: int
    width: int
    height: int
    blocks: list[Block] = field(default_factory=list)
