from dataclasses import dataclass


@dataclass(frozen=True)
class LineItem:
    description: str
    cents: int


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    items: tuple[LineItem, ...]
