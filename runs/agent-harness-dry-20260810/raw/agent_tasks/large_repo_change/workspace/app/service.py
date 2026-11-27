from app.models import Invoice


def subtotal_cents(invoice: Invoice) -> int:
    return sum(item.cents for item in invoice.items)


def total_cents(invoice: Invoice) -> int:
    return subtotal_cents(invoice)
