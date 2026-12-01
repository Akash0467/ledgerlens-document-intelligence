# LedgerLens architecture

```mermaid
flowchart TD
    UI["React workspace"] --> API["FastAPI + session authentication"]
    API --> DB["SQLite WAL: records, pages, jobs, history"]
    API --> FILES["Private original files"]
    WORKER["Independent worker process"] --> DB
    WORKER --> FILES
    WORKER --> PARSE["PDF / image OCR / spreadsheet parsers"]
    PARSE --> EXTRACT["Local rules or structured LLM extraction"]
    EXTRACT --> VALIDATE["Decimal validation and duplicate checks"]
    VALIDATE --> DB
    API --> SEARCH["Keyword + LSI or neural embeddings"]
    SEARCH --> DB
```

Uploads stream to UUID-named files. The response returns queued jobs immediately; closing the browser has no effect on processing. The worker claims the oldest job inside a SQLite `BEGIN IMMEDIATE` transaction. Jobs have owner IDs, attempts and expiring leases with a 20-second heartbeat. Claims are safe across several worker processes on the same machine. An expired job is recovered by another worker; stale workers cannot write results. Failed jobs retain their original files and can be requeued through the API. Each page is saved independently before extraction. Final results use optimistic versions for manual corrections and append before/after history.

The default launcher starts one worker alongside the API. For an independent service, set START_WORKER=0 on the API and run `python -m app.worker` with the same environment and DATA_DIR. This worker continues when the API restarts. Avoid uvicorn `--reload` during evaluations.

## Stack decisions and deployment boundary

Python/FastAPI keeps parsers, OCR and backend in one language. React is a small build served on the same origin, with no CDN dependencies. Native text uses PyMuPDF; scanned pages use Tesseract with EXIF orientation, grayscale, resizing, autocontrast and sharpening. OpenPyXL reads XLSX values; xlrd reads XLS; CSV is dialect-aware. Formula cells use stored values and never execute formulas or macros. A password-protected PDF is rejected for review.

SQLite WAL and a persistent job table are alternatives to PostgreSQL/Redis for a portable single-host assessment. No additional database or broker installation is needed. Database schema and local corpus search are intentionally small. SQLite, scan-based keyword search and corpus-wide LSI are not a claimed multi-server production architecture. At thousands of documents daily, move persistence to PostgreSQL, keyword search to a full-text index, embeddings to pgvector, and jobs to a durable broker with separately scaled workers. Preserve atomic claims, audit versions and leases when migrating. No unmeasured high-volume throughput claims are made.

## Extraction and search

`EXTRACTION_MODE=local`: deterministic extraction for labeled invoice fields, pipe tables and columnar invoice registers. This is not a language model. It never estimates absent scalar fields. Unclear numbers remain null. It is the mode measured in the included evaluation.

`EXTRACTION_MODE=openai`: provider-compatible AI extraction. The OpenAI endpoint uses strict JSON Schema requests; the Groq endpoint uses JSON object mode, explicit schema instructions and local validation, with a review flag for normalized invoice envelopes. The model receives untrusted text, no tools, and a fixed prompt. Responses must pass Pydantic types, finite decimal checks and financial validation. Missing values remain null and uncertain fields are review flags. Rate limits and transient errors are retried. Refusals, truncation and invalid schema output fail the job; the application never silently replaces a failed AI response with local results. Text is sent to the configured provider only when this mode is enabled. Do not use real sensitive financial or healthcare documents without the organization's authorization and approved provider configuration.

`SEARCH_MODE=local`: TF-IDF + corpus latent semantic indexing (SVD), with a small disclosed business concept vocabulary. For tiny corpora, TF-IDF similarity is used. This can connect e.g. healthcare to medical invoices, but has limited language/generalization coverage. `SEARCH_MODE=openai` with a key uses text-embedding-3-small cosine similarity and persistent embeddings instead. Correction/reprocessing invalidates cached vectors. The reproducible local evaluation had no external credential. Later user-run Groq screenshots are recorded separately; automated provider tests still use mocked HTTP responses. Neural embeddings were not evaluated live.

Cross-verification joins normalized invoice number + supplier across selected documents, compares decimal-normalized totals and line items, and reports differences and missing invoices. It supports PDF/PDF, PDF/Excel and other processed format combinations. It does not assert two differently named suppliers are the same legal entity.

## Resource and security controls

Single workspace login, HMAC-signed HttpOnly SameSite cookies, 12-hour expiry, unique production password enforcement, secure cookies in production, cross-origin write checks, same-origin frontend, restrictive CSP, content signature/extension checks, UUID storage paths, private data directory, bounded batch/file/page/cell/text sizes, XLSX expanded-size checks, bounded OCR timeout, job duration checks, immutable source downloads and audit history. No API key is sent to the browser. Do not commit .env or data. The container runs as an unprivileged user with a 2GB memory limit in Compose.

Behind an HTTPS reverse proxy set APP_ENV=production and a strong APP_PASSWORD; preserve the original Host and Origin. Bind the application to a private network. Use encrypted storage/backups, an approved retention policy, process monitoring and organization identity controls for production. Login throttling is per API process, not a distributed rate limiter. The application is a single workspace, not a multi-tenant authorization product. OCR currently uses English language data. Poor scans, handwriting, rotated text blocks and unsupported invoice layouts need manual review or a different OCR model.
