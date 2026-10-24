import unittest

from app.api import invoice_payload
from app.models import Invoice, LineItem
from app.service import subtotal_cents, total_cents


class InvoiceTests(unittest.TestCase):
    def test_default_tax_preserves_existing_total(self):
        invoice = Invoice("A", (LineItem("one", 1000), LineItem("two", 500)))
        self.assertEqual(total_cents(invoice), 1500)

    def test_tax_is_rounded_and_exposed(self):
        invoice = Invoice(
            "B",
            (LineItem("service", 1999),),
            tax_basis_points=825,
        )
        self.assertEqual(subtotal_cents(invoice), 1999)
        self.assertEqual(total_cents(invoice), 2164)
        self.assertEqual(
            invoice_payload(invoice),
            {
                "invoice_id": "B",
                "subtotal_cents": 1999,
                "tax_cents": 165,
                "total_cents": 2164,
            },
        )

    def test_negative_tax_is_rejected(self):
        with self.assertRaises(ValueError):
            Invoice("C", (), tax_basis_points=-1)


if __name__ == "__main__":
    unittest.main()
