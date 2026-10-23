# Task: add invoice tax support across the repository

Add a non-negative integer `tax_basis_points` field to `Invoice` (default 0), include tax in `total_cents`, and expose both `subtotal_cents`, `tax_cents`, and `total_cents` from `invoice_payload`. Round tax to the nearest cent using integer arithmetic. Preserve existing callers, inspect the large reference tree as needed, run all tests, and add no dependencies.
