from app.models import Invoice


def subtotal_cents(invoice: Invoice) -> int:
    return sum(item.cents for item in invoice.items)


def tax_cents(invoice: Invoice) -> int:
    """Tax in whole cents, rounded to the nearest cent via integer arithmetic."""
    return (subtotal_cents(invoice) * invoice.tax_basis_points + 5000) // 10000


def total_cents(invoice: Invoice) -> int:
    return subtotal_cents(invoice) + tax_cents(invoice)
