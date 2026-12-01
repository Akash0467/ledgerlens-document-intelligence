# User-run Groq observations (2026-12-01)

The candidate ran the app on their Windows computer using their own Groq API credential. The build environment never received that credential. This section transcribes user-supplied runtime screenshots after the JSON compatibility fix. It is a functional observation record, separate from the reproducible local evaluation in metrics.json.

| Fixture | Displayed records | Displayed status | Displayed processing time |
|---|---:|---|---:|
| 01-digital-invoice.pdf | 1 | Completed | 1.09 seconds |
| 02-scanned-invoice.png | 1 | Needs review (duplicate invoice) | 1.19 seconds |
| 03-photo-invoice.jpg | 1 | Completed | 1.2 seconds |
| 04-multipage-invoices.tiff | 2 | Completed | 2.6 seconds |
| 05-scanned-invoice.pdf | 1 | Completed | 1.4 seconds |
| 06-multiple-invoices.pdf | 2 | Completed | 2.5 seconds |
| 07-multiple-sheets.xlsx | 2 | Completed | 2.7 seconds |
| 08-legacy-invoice.xls | 1 | Completed | 1.2 seconds |
| 09-invoice.csv | 1 | Completed | 1.3 seconds |

The PDF and PNG detail screenshots explicitly display AI extraction. The following batch results were reported after the same Groq mode was configured. List-view times are rounded by the UI. Nine files produced the expected total of twelve invoice records. The PNG duplicate flag indicates completed extraction with manual review, not a processing failure.

Screenshots for the first PDF and PNG show matching expected scalar values, totals and line items. Other screenshots show status and record counts; their complete field-level outputs were not independently received or scored. Therefore these observations do not establish a bulk Groq exact-match accuracy figure. There is no invented live-model accuracy percentage, cost figure or general throughput claim.

The initial Groq strict-schema attempts failed with HTTP 400 because the generated object lacked the invoices wrapper. The current adapter uses explicit JSON instructions, JSON object mode and application-side schema/Decimal/source checks. Known bare invoice objects can be wrapped and are flagged for review. Unknown shapes and non-finite values are rejected, with up to three format attempts. Error messages redact credentials.

Remaining evaluation limits: unseen real client documents, all fields on the complete labeled set in live AI mode, model cost, large scanned PDFs, 1000-page AI processing and concurrent production traffic have not been measured. The included 1000-page benchmark is digital PDF plus LOCAL extraction. The app's portable SQLite/LSI design remains a single-host assessment implementation.
