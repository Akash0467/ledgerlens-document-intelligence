import sqlite3, json, time
from contextlib import contextmanager
from .config import DB

SCHEMA = '''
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
'''

@contextmanager
def connect():
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.execute('PRAGMA busy_timeout=30000')
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()

def init():
    with connect() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript(SCHEMA)

def history(c, did, event, details):
    c.execute('INSERT INTO history(document_id,at,event,details) VALUES(?,?,?,?)',
              (did,time.time(),event,json.dumps(details,ensure_ascii=False)))

def get(did, full=False):
    with connect() as c:
        row=c.execute('SELECT * FROM documents WHERE id=?',(did,)).fetchone()
        if not row: return None
        d=dict(row)
        for k in ['result','validation']: d[k]=json.loads(d[k]) if d[k] else None
        d.pop('worker',None); d.pop('lease_until',None)
        if full:
            d['pages']=[{**dict(r), 'warnings':json.loads(r['warnings'])} for r in c.execute('SELECT ordinal,location,text,method,warnings FROM pages WHERE document_id=? ORDER BY ordinal',(did,))]
            d['history']=[{**dict(r),'details':json.loads(r['details'])} for r in c.execute('SELECT at,event,details FROM history WHERE document_id=? ORDER BY id',(did,))]
        return d
