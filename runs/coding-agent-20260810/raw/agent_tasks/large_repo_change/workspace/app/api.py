from app.models import Invoice
from app.service import total_cents


def invoice_payload(invoice: Invoice) -> dict:
    return {"invoice_id": invoice.invoice_id, "total_cents": total_cents(invoice)}
