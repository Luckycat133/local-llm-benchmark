from app.models import Invoice
from app.service import subtotal_cents, tax_cents, total_cents


def invoice_payload(invoice: Invoice) -> dict:
    return {
        "invoice_id": invoice.invoice_id,
        "subtotal_cents": subtotal_cents(invoice),
        "tax_cents": tax_cents(invoice),
        "total_cents": total_cents(invoice),
    }
