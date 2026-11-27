# Task: remove SQL injection

`find_user` constructs SQL with untrusted input. Replace it with a parameterized query compatible with Python DB-API, preserve the returned row, and run all tests. Do not escape manually, change tests, or add dependencies.
