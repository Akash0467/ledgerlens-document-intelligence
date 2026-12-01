# প্রথমে যেভাবে অ্যাপ চালাবে

এটি Python backend ও React frontend দিয়ে বানানো ওয়েব অ্যাপ। তোমার কম্পিউটারে চালিয়ে ব্রাউজার থেকে ব্যবহার করবে। React-এর তৈরি build দেওয়া আছে, তাই শুধু চালাতে Node.js লাগবে না।

## Windows-এ সহজ পদ্ধতি

১. সম্পূর্ণ ZIP Extract করো। ভেতরের `document-intelligence` ফোল্ডারে ঢুকবে।
২. কম্পিউটারে Python 3.12 ইনস্টল থাকতে হবে। ইনস্টলের সময় “Add Python to PATH” দিতে হবে।
৩. ছবি বা scanned PDF পড়তে Tesseract OCR-এর English language data-সহ ইনস্টল লাগবে। ইনস্টল নির্দেশনা: https://tesseract-ocr.github.io/tessdoc/Installation.html । এটি না থাকলে সাধারণ digital PDF, Excel ও CSV দিয়ে শুরু করতে পারবে।
৪. `start_windows.bat` ডাবল ক্লিক করো। প্রথমবার ইন্টারনেট দিয়ে Python packages ইনস্টল হবে। Command window বন্ধ করবে না।
৫. ব্রাউজারে `http://127.0.0.1:8000` খোলো।
৬. Local demo password: **demo-change-me**।

এই Windows launcher ফাইল দেওয়া আছে; Windows কম্পিউটারে সরাসরি পরীক্ষা করা হয়নি। Backend, frontend build এবং browser workflow Linux build environment-এ পরীক্ষা করা হয়েছে। কোনো error এলে পুরো error text জানাবে।

## প্রথমে কোন ফাইল দিয়ে দেখবে

`samples` ফোল্ডারের 01 থেকে 17 নম্বর ফাইলগুলো ব্যবহার করবে। একসঙ্গে একাধিক ফাইল upload করা যাবে। 13 নম্বর ফাইলটি ইচ্ছা করে নষ্ট করা; এটি Failed দেখানোই সঠিক। 10 নম্বরে হিসাবের অসংগতি, 11 নম্বরে তথ্য অনুপস্থিত, 15 ও 16 নম্বরে একই invoice আছে।

15 ও 16 নম্বর ফাইলের checkbox সিলেক্ট করে Compare চাপলে PDF ও Excel-এর তথ্য মিলিয়ে দেখাবে। যেকোনো finished document খুলে Source & text, Processing history এবং Export JSON দেখতে পারবে। ভুল তথ্য সংশোধন করে note দিয়ে Save & revalidate চাপবে। মূল ফাইল বদলাবে না; সংশোধনের history থাকবে। বাস্তব invoice-এর printed total ভুল দেখালে প্রকৃত তথ্য যাচাই ছাড়া বদলাবে না।

## AI key সম্পর্কে গুরুত্বপূর্ণ কথা

প্রথমবার অ্যাপটি **Local extraction** mode-এ চলবে। এখানে পরিচিত label ও table থেকে তথ্য বের হয়। এটি general-purpose AI model নয়। আলাদা layout-এর জটিল invoice বুঝতে `.env` ফাইলে AI API key দিয়ে `EXTRACTION_MODE=openai` করতে হবে। বিস্তারিত README-তে আছে। Key কখনো chat, screenshot বা Git-এ প্রকাশ করবে না।

Groq দিয়ে তোমার কম্পিউটারে নয়টি নমুনা ফাইলের live processing যাচাই হয়েছে; বিস্তারিত evaluation/GROQ_RUNTIME_OBSERVATIONS.md-তে আছে। Build environment-এ কোনো real API key নেওয়া হয়নি। স্থানীয় নমুনার test report-কে বাস্তব সব invoice-এর accuracy হিসেবে বলবে না। ১,০০০ পৃষ্ঠার পরীক্ষা digital PDF-এর; scanned PDF-এর ১,০০০ পৃষ্ঠা OCR করার পরীক্ষা নয়।

## জমা দেওয়ার আগে

- `docs/walkthrough.mp4` দেখে অ্যাপের কাজ বোঝো।
- `evaluation/REPORT.md` ও `docs/AI_DISCLOSURE.md` পড়ো।
- নিজের কম্পিউটারে অ্যাপ চালিয়ে test করো।
- Git bundle থেকে repository তৈরি করে নিজের Git hosting-এ push করে লিংক নিতে হবে। README-তে command আছে।
- AI-assisted development disclosure সত্যভাবে রাখবে।
- CV, portfolio, repository link এবং assessment-এর প্রয়োজনীয় ফাইল একই recruitment email-এ Reply All করে দেবে।

## নতুন সম্পূর্ণ source package সম্পর্কে

এই 1.0.3 release-এ আগের Groq fix দুটি একত্রে আছে। তোমার বর্তমান patched app কাজ করলে সেটি আবার install করার প্রয়োজন নেই। এটি বর্তমান source ও জমা দেওয়ার documentation-এর জন্য। পুরোনো .env ও data ফোল্ডারে তোমার ব্যক্তিগত key ও document থাকে; সেগুলো private রাখবে। নতুন release-এর template দিয়ে নিজের কাজ করা .env overwrite করবে না।
