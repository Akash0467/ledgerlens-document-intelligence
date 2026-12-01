# Assessment traceability

| Requirement | Implementation | Verification |
|---|---|---|
| PDF, JPG, PNG, TIFF, XLSX, XLS, CSV | app/parsing.py | real parser tests and 17-fixture evaluation |
| Multi-page PDFs / multiple sheets | page iterator / workbook sheets | TIFF, PDF, XLSX fixtures; 1000-page digital PDF |
| Digital text / scanned OCR | PyMuPDF / Tesseract | digital and scanned PDF, PNG, JPG, TIFF |
| Poor quality / corrupt files | preprocessing, time/resource limits, failed jobs | low-contrast fixture, corrupted file, encrypted PDF test |
| Invoice fields and line items | local_extract / ai_extract (Groq JSON object + local validation; OpenAI strict schema) | 152 labeled scalar fields and 19 line-item records |
| Structured JSON, unknowns | Pydantic, Decimal, nulls, uncertainty flags | missing/unclear values and invalid AI payload tests |
| Financial checks, duplicates | app/validation.py | arithmetic, missing fields, repeated invoices |
| API and background processing | app/main.py and app/worker.py | API tests, lease recovery, end-to-end server evaluation |
| Metadata, text, results, errors, history | SQLite tables | schema, API detail and history assertions |
| Keyword and semantic search | scan filtering, local LSI / optional embeddings | keyword and paraphrase semantic test |
| React upload/progress/review/correct/search | frontend/src/main.jsx | recorded UI walkthrough + browser smoke report |
| PDF/PDF, PDF/Excel comparison | POST /api/compare | exact matches, changed amounts, missing records |
| Failed-job reprocessing | POST /api/documents/{id}/retry | retry tests and walkthrough |
| Automated tests | tests/ | evaluation/test-output.txt and tests.xml |
| Measured evaluation | scripts/evaluate.py | evaluation/metrics.json, metrics.csv and REPORT.md |
| Diagram and schema | docs/ARCHITECTURE.md, DATABASE.md | Mermaid diagrams + executable DDL |
| Recorded walkthrough | docs/walkthrough.mp4 | actual app recording; local extraction mode |
| Prompts and AI disclosure | docs/AI_DISCLOSURE.md | included verbatim prompt and provider test boundary |
| Git repository | local commit and source bundle | repository history, portable git bundle |

Groq live extraction was observed on nine synthetic user-run fixtures after the compatibility fix; full field-level live accuracy is unmeasured. OpenAI and neural embedding calls remain contract-tested only. See evaluation/GROQ_RUNTIME_OBSERVATIONS.md. Docker configuration is supplied; no Docker daemon was available in the build environment, so a container build has not been claimed. Real-world invoice generalization and 1000-page scanned PDF performance remain unmeasured.
