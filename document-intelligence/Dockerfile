FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/app/data
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --uid 10001 --create-home ledger && mkdir /app/data && chown ledger:ledger /app/data
COPY --chown=ledger:ledger app/ ./app/
COPY --chown=ledger:ledger run.py ./
COPY --from=frontend --chown=ledger:ledger /build/dist/ ./frontend/dist/
USER ledger
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-proxy-headers"]
