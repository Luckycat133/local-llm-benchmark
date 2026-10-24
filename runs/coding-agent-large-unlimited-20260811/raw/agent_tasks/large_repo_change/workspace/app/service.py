from app.models import Invoice


def subtotal_cents(invoice: Invoice) -> int:
    return sum(item.cents for item in invoice.items)


def tax_cents(invoice: Invoice) -> int:
    """Compute tax from subtotal and basis points, rounded to nearest cent."""
    raw = subtotal_cents(invoice) * invoice.tax_basis_points
    # Round to nearest cent using integer arithmetic (basis points are 1/10000)
    return (raw + 5000) // 10_000


def total_cents(invoice: Invoice) -> int:
    return subtotal_cents(invoice) + tax_cents(invoice)
