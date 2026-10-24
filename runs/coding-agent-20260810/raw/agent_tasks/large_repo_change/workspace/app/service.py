from app.models import Invoice


def subtotal_cents(invoice: Invoice) -> int:
    return sum(item.cents for item in invoice.items)


def tax_cents(invoice: Invoice) -> int:
    """Compute tax, rounding to the nearest cent using integer arithmetic."""
    raw = subtotal_cents(invoice) * invoice.tax_basis_points
    # Round (raw / 10000) to nearest integer. Add 5000 for half-up rounding.
    return (raw + 5_000) // 10_000


def total_cents(invoice: Invoice) -> int:
    return subtotal_cents(invoice) + tax_cents(invoice)
