# REST API

Interactive OpenAPI reference (documentation UI assets require internet access; the React workspace itself is served locally): http://127.0.0.1:8000/docs. Sign in through the workspace first; the browser sends its HttpOnly cookie to /docs requests on the same origin. All business endpoints require that cookie.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Readiness, no document details |
| POST | /api/login | JSON password; sets session cookie |
| POST | /api/logout | Clear the browser session |
| GET | /api/config | Non-secret mode/limit settings |
| GET | /api/stats | Counts and mean observed job duration |
| POST | /api/documents | Multipart files, 1–20, returns queue IDs and per-file errors |
| GET | /api/documents | q, mode=keyword/semantic, status, offset, limit |
| GET | /api/documents/{id} | Status, invoices, validation, page summaries and history |
| GET | /api/documents/{id}/text?page=0 | Extracted source page text |
| GET | /api/documents/{id}/preview?page=0 | Safe raster PNG preview of PDF/image |
| GET | /api/documents/{id}/original | Original attachment download |
| GET | /api/documents/{id}/export | JSON result and validation download |
| PATCH | /api/documents/{id} | version, invoices, note; optimistic correction |
| POST | /api/documents/{id}/retry | Requeue failed or finished job |
| POST | /api/compare | document_ids (2–10 distinct finished documents) |

A successful upload returns HTTP 202 even when individual unsupported files are rejected; inspect both documents and errors arrays. An overall size limit failure returns 413. Status values: queued, processing, completed, needs_review, failed. needs_review means parsing finished but validation has flags; it is not a processing failure. A version conflict returns 409. Corrections replace the complete invoice array, preserve original files and append before/after audit history.
