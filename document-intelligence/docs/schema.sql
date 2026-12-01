-- Applied automatically by app/db.py.

CREATE TABLE IF NOT EXISTS documents (
 id TEXT PRIMARY KEY, filename TEXT NOT NULL, extension TEXT NOT NULL,
 size INTEGER NOT NULL, sha256 TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued',
 progress INTEGER NOT NULL DEFAULT 0, stage TEXT NOT NULL DEFAULT 'Queued',
 created REAL NOT NULL, updated REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
 lease_until REAL, worker TEXT, error TEXT, result TEXT, validation TEXT,
 version INTEGER NOT NULL DEFAULT 0, duration REAL, extraction_mode TEXT);
CREATE INDEX IF NOT EXISTS ix_status ON documents(status,created);
CREATE INDEX IF NOT EXISTS ix_hash ON documents(sha256);
CREATE TABLE IF NOT EXISTS pages (
 document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 ordinal INTEGER NOT NULL, location TEXT NOT NULL, text TEXT NOT NULL,
 method TEXT NOT NULL, warnings TEXT NOT NULL,
 PRIMARY KEY(document_id,ordinal));
CREATE TABLE IF NOT EXISTS history (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 at REAL NOT NULL, event TEXT NOT NULL, details TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS vectors (
 document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 provider TEXT NOT NULL, embedding TEXT NOT NULL,
 PRIMARY KEY(document_id,provider));
