# Agent benchmark task

Fix both defects in this repository:

1. A string value of `"false"` is incorrectly interpreted as enabled.
2. The user lookup is vulnerable to SQL injection.

Keep the public API unchanged, make the smallest reasonable patch, and run the test suite. Do not add third-party dependencies.

Validation command:

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
```
