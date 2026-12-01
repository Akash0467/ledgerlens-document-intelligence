# অ্যাপটি কীভাবে কাজ করে

এটি একটি React frontend এবং Python backend-এর ওয়েব অ্যাপ। সাধারণ ওয়েবসাইটের মতো ব্রাউজার ব্যবহার করবে, কিন্তু ভেতরে আলাদা worker document পড়ার কাজ করে।

১. Login: workspace password যাচাই করে browser-এ একটি HttpOnly session cookie দেয়। API key ব্রাউজারে যায় না।
২. Upload: ফাইলের ধরন, আকার ও signature যাচাই করে UUID নামে private folder-এ রাখে। Database-এ queued job তৈরি হয়।
৩. Background worker: আলাদা process job নেয়। Browser বন্ধ হলেও এই process চালু থাকলে কাজ চলতে থাকে। App-এর terminal বন্ধ হলে embedded worker-ও থামে; পরে lease recovery এবং retry দিয়ে পুনরায় চালানো যায়।
৪. Text extraction: digital PDF থেকে লেখা সরাসরি পড়ে। ছবি ও scanned PDF-এ Tesseract OCR ব্যবহার করে। XLSX/XLS/CSV-এর row ও sheet আলাদা করে পড়ে।
৫. Invoice extraction: Local mode-এ নির্দিষ্ট label/table-এর নিয়ম ব্যবহার করে। AI mode-এ extracted text configured provider-এ পাঠায়। Groq-এর JSON output অ্যাপের নির্দিষ্ট invoice model-এ validate হয়।
৬. Validation: Decimal দিয়ে quantity×price, subtotal, tax, total যাচাই করে। Missing/uncertain field ও duplicate invoice flag করে। যেসব মোটে discount, fee বা credit note আছে, সেগুলোর জন্য মানুষের review দরকার হতে পারে।
৭. Correction: ব্যবহারকারী তথ্য সংশোধন করলে নতুন version ও before/after history রেখে revalidate করে। মূল uploaded file বদলায় না।
৮. Search: Keyword search এবং স্থানীয় LSI/concept search আছে। Groq ব্যবহার করলেই neural embedding search চালু হয় না। আলাদা supported embeddings provider ছাড়া এই release-এর SEARCH_MODE=local রাখতে হবে।
৯. Comparison: invoice number ও supplier মিলিয়ে একাধিক processed document-এর scalar value ও line item তুলনা করে। সংখ্যার 110 এবং 110.00 একই হিসেবে ধরে।

## কোন source file কী করে

| ফাইল | দায়িত্ব |
|---|---|
| frontend/src/main.jsx | Dashboard, upload, review, correction, search ও compare UI |
| app/main.py | Login ও REST API |
| app/worker.py | Durable background queue, lease, retry ও processing orchestration |
| app/parsing.py | PDF, OCR, image ও spreadsheet parsing |
| app/extraction.py | Local rules, AI prompt/API call, JSON validation ও source guards |
| app/validation.py | Missing field, হিসাব ও duplicate পরীক্ষা |
| app/search.py | Keyword-adjacent local semantic search ও optional neural embeddings |
| app/db.py | SQLite schema ও database helper |
| app/runtime.py | .env ও Tesseract discovery, port preflight |
| run.py | Local launcher |

সব sample সফল হওয়া মানে যেকোনো বাস্তব invoice-এ একই accuracy পাওয়া নিশ্চিত নয়। নতুন template, খুব খারাপ scan, handwritten text ও production volume আলাদা করে পরীক্ষা করতে হবে। Implementation-এ AI সহায়তা নেওয়ার disclosure জমার সময় রাখবে।
