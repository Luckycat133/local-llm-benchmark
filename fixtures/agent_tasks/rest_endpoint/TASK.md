# Task: add a notes endpoint

Add `POST /notes` support to `app/router.py`. A valid JSON-like payload contains a non-empty string `title`; return status 201 and a body containing `id=1` and the trimmed title. Invalid payloads return status 400 with `{"error": "title_required"}`. Preserve `GET /status`, run all tests, and add no dependencies.
