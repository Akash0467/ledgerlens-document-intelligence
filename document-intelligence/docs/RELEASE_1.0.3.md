# Release 1.0.3

This consolidated source contains the 1.0.1 and 1.0.2 Groq fixes, updated tests, and current documentation. Existing installations with the applied fixes already process the user's samples; reinstalling is unnecessary just to continue that work.

Changes:

- Groq receives JSON object mode plus explicit root/schema instructions. Application-side parsing, finite Decimal checks, source-presence guards and financial validation remain mandatory.
- Recognized single-invoice envelopes are normalized with a review flag. Unknown shapes/invalid numbers are rejected, with bounded format retries.
- Failed API jobs display bounded, credential-redacted provider errors and retain the attempted extraction mode.
- The launcher loads duplicate .env entries consistently (last entry wins within the file; exported environment variables take precedence), warns with names only, and detects Tesseract in Windows LocalAppData/Program Files or a custom path.
- Port preflight prevents starting another worker when the configured listener is already reachable. It does not terminate arbitrary processes.
- .env.groq.example, user-run Groq observations and updated traceability are included.

This release does not contain the candidate's private API key, .env, database, session signing key or personal uploads. For a fresh installation configure the chosen template locally. Preserve existing private settings/data when updating. Backup folders from earlier patches may contain API keys and must stay private.

Before recruitment submission: restore/push the Git bundle to the candidate's own Git hosting account, run the application, include the AI-assisted development disclosure, and record a walkthrough the candidate can explain. The included recording is the earlier local-mode functional demonstration; it is not a live Groq recording. The library/archive link is not a hosted running application.
