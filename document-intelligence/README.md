# LedgerLens 1.0.3 — AI Document Intelligence

A working single-workspace React + Python app for business document ingestion, OCR, invoice extraction, financial validation, corrections, cross-document comparison and search.

**Read before submitting:** the included measured evaluation uses local rule extraction on synthetic labeled fixtures. Live Groq extraction was subsequently verified by the user on nine synthetic files; those observations are separate from the reproducible local metrics. See evaluation/GROQ_RUNTIME_OBSERVATIONS.md. Neural embeddings remain unmeasured. This is an assessment implementation with disclosed production limitations, not a guarantee of perfect results on arbitrary documents. See docs/AI_DISCLOSURE.md and evaluation/REPORT.md.

## Run locally (Windows, macOS or Linux)

Python 3.12 is recommended. The React production build is already included, so Node is not needed just to run the app.

1. Extract the complete archive and open a terminal inside `document-intelligence`.
2. Create a Python environment:

   ```sh
   python -m venv .venv
   ```

3. Activate it:
   - Windows PowerShell: `.venv\Scripts\Activate.ps1`
   - Windows Command Prompt: `.venv\Scripts\activate.bat`
   - macOS/Linux: `source .venv/bin/activate`
4. Install dependencies:

   ```sh
   python -m pip install -r requirements-tested.txt
   ```

5. Install Tesseract OCR and its English language data. The launcher detects both per-user Windows LocalAppData and Program Files installations, or a custom TESSERACT_CMD. Ensure `tesseract --version` works in the terminal. Linux Debian/Ubuntu: `sudo apt-get install tesseract-ocr tesseract-ocr-eng`. For Windows/macOS installation choices see https://tesseract-ocr.github.io/tessdoc/Installation.html . Digital PDFs and spreadsheets work without it; scanned PDFs and images require it.
6. Copy `.env.example` to `.env`. Local demo password: **demo-change-me**. Set a unique password before exposing the app.
7. Start:

   ```sh
   python run.py
   ```

8. Open http://127.0.0.1:8000 and sign in. Keep the terminal open while processing. Closing the browser does not stop the worker.

No AI API key is needed for the default local demo. Uploaded files and results persist under `data/`. Do not share that folder or commit it. A prebuilt Windows executable is not included. If port 8000 is occupied, the launcher stops with instructions before starting another worker; close the old app server and launch once.

## Docker option

Copy `.env.example` to `.env`, then:

```sh
docker compose up --build
```

This includes Tesseract, Python, React build and persistent storage, binding to localhost:8000. Docker itself must be installed. The configuration has not been built in the authoring environment because no Docker daemon was available. Local Python execution and the REST/worker pipeline were tested.

## Groq setup (verified by the user)

For a new installation, copy `.env.groq.example` to `.env` and replace `REPLACE_WITH_YOUR_GROQ_KEY` locally. For an existing installation, keep its private `.env` and update the named settings below in place. Do not overwrite a working credential or Tesseract path with a template.

```dotenv
EXTRACTION_MODE=openai
SEARCH_MODE=local
OPENAI_API_KEY=your-own-Groq-key
OPENAI_MODEL=openai/gpt-oss-20b
OPENAI_BASE_URL=https://api.groq.com/openai/v1
```

`openai` here selects the compatible HTTP adapter; the base URL chooses Groq. The Groq host uses JSON object mode and explicit schema instructions, followed by independent Pydantic, Decimal, source-presence and financial checks. OpenAI's own endpoint retains strict JSON Schema requests. No Groq embedding endpoint is assumed: keep SEARCH_MODE=local for this configuration.

Stop the old server fully, restart once and reprocess a small sample. In the signed-in app tab, type `http://127.0.0.1:8000/api/config` directly into the address bar to inspect non-secret settings. Clicking a link from an external site can omit the Strict session cookie; a sign-in error in that case is not evidence that extraction is broken.

The launcher respects existing exported environment variables. Inside .env, the last duplicate key wins, with a warning listing duplicate key names only. Keep one active line per setting for clarity. Comments starting with # are ignored.

User-run results for all specified file formats and multiple pages/sheets are recorded in evaluation/GROQ_RUNTIME_OBSERVATIONS.md. They are not a representative accuracy benchmark. No real API key, private .env, session key or uploaded user documents are included in this source release.

## OpenAI setup

Edit `.env`, then restart `python run.py`:

```dotenv
EXTRACTION_MODE=openai
SEARCH_MODE=openai
OPENAI_API_KEY=your-real-server-side-key
OPENAI_MODEL=gpt-4.1-mini
OPENAI_BASE_URL=https://api.openai.com/v1
```

Use a model your provider/account supports with strict JSON Schema. A ChatGPT subscription is separate from an API credential. Never paste the key into frontend code or commit `.env`. Invoice text will be sent to the configured provider. Model outputs still need human review. AI failures show a redacted provider message and can be retried; they never masquerade as successful local extraction. Failed jobs are labeled with their attempted extraction mode. Other OpenAI-compatible providers can be configured through the base URL/model, but their strict structured-output compatibility has not been established. Groq has its own JSON-mode adapter described above.

`EXTRACTION_MODE=local` supports labeled invoice fields such as `Invoice Number: INV-001`, pipe-separated line item tables and columnar spreadsheet registers. Local extraction is deliberately limited. Unknown values remain null. Local search uses LSI with a small business concept vocabulary; general neural search needs the embeddings configuration above.

## Try the supplied examples

Upload files from `samples/` in a batch (omit the separate `scale-1000-pages.pdf` initially).

- 01: digital PDF; 02–05: image/scanned formats; 06: multiple invoices.
- 07: multi-sheet XLSX; 08: XLS; 09: CSV.
- 10: intentionally wrong total; 11: missing fields; 12: low contrast.
- 13: deliberately corrupted PDF, expected to fail.
- 14: non-invoice, expected to require review with no invented record.
- 15 and 16: same invoice in PDF and Excel, expected to trigger duplicate review.
- 17: multi-invoice CSV register.

Select two finished files with the checkboxes and click Compare. Compare 15 and 16 for a PDF/Excel match. Change a total, save with a note, then compare again to see a mismatch. In Document Details use Source & text, Processing history, Export JSON or Reprocess file. For invoice 10 the sample's printed total is intentionally wrong: do not silently "correct" a genuine client invoice just to pass arithmetic. Human review must establish the real amount.

## Development and tests

```sh
python scripts/make_samples.py
python -m pytest -q --junitxml=evaluation/tests.xml
python scripts/evaluate.py
```

Evaluation creates an isolated temporary server/database, uploads the 17 labeled files, waits for actual worker completion, measures outputs, and separately processes the 1000-page digital PDF. It does not delete your `data/`. Generated metrics overwrite evaluation/metrics.json and metrics.csv. See evaluation/REPORT.md for the shipped run and its limits. Provider tests use mock responses, not paid live calls.

To rebuild the frontend (Node 22+):

```sh
cd frontend
npm ci
npm run build
```

Optional browser checks: install Playwright and its Chromium/ffmpeg, then run `python scripts/browser_smoke.py`. Screenshots stay under ignored tmp/; RECORD_VIDEO=1 enables recording. Runtime uses the compiled dist build. Backend reads environment variables; `run.py` loads .env. Direct uvicorn/worker commands require those variables exported in the shell. For independent workers set START_WORKER=0 on the API and start one or more `python -m app.worker` processes with the same DATA_DIR and configuration.

## Repository, diagrams and submission

The release includes a portable `LedgerLens.git.bundle`. To restore the complete source history:

```sh
git clone LedgerLens.git.bundle ledgerlens
```

The candidate can push that repository to their own Git hosting account and submit its URL. No external repository has been published automatically.

- docs/ARCHITECTURE.md: architecture diagram, design decisions and deployment limits.
- docs/DATABASE.md: schema diagram; executable SQL is in app/db.py.
- docs/API.md and live /docs: API reference.
- docs/REQUIREMENTS.md: assignment coverage and test mapping.
- evaluation/: labeled data, actual metrics, test output and evaluation report.
- docs/walkthrough.mp4: recorded operation of the actual local app, without audio.
- docs/AI_DISCLOSURE.md and app/extraction.py: AI-assisted development disclosure and runtime prompt.
- docs/START_HERE_BN.md: short Bangla startup guide.

## Operational limits

Single workspace, English OCR, single-host SQLite queue, 100MB/file, 20 files/request (500MB total default), 1200 pages/file, one million spreadsheet cells, 20 million extracted text characters/document, 90-second OCR timeout/page and four-hour job time guard. Large workbooks with over 60,000 text characters in one sheet must be split for AI extraction. Limits are configurable where exposed. A killed worker's lease is reclaimed within approximately three minutes. Repeated lease failures stop after three claims until manual retry. See docs/ARCHITECTURE.md for production migration and safety details.

Accuracy figures from synthetic fixtures are not real-world accuracy claims. No uptime SLA, compliance certification, scanned-1000-page benchmark, representative live-model accuracy benchmark or unlimited concurrency result is claimed.

Release notes: docs/RELEASE_1.0.3.md. Bangla architecture explanation: docs/UNDERSTAND_THE_APP_BN.md.
