from dataclasses import dataclass


@dataclass(frozen=True)
class LineItem:
    description: str
    cents: int


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    items: tuple[LineItem, ...]
    tax_basis_points: int = 0

    def __post_init__(self) -> None:
        if (
            not isinstance(self.tax_basis_points, int)
            or isinstance(self.tax_basis_points, bool)
            or self.tax_basis_points < 0
        ):
            raise ValueError("tax_basis_points must be a non-negative integer")
