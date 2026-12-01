"""Durable SQLite jobs. Independent process; atomic claims and expiring leases.
A heartbeat runs separately from OCR and network calls. A stale worker cannot commit.
"""
import json,time,uuid,threading,logging,os,signal
from .db import connect,history,init
from . import config
from .parsing import pages
from .extraction import extract,merge_invoices
from .validation import revalidate_all
LOG=logging.getLogger(__name__)
LEASE=180

def claim(worker):
    now=time.time()
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        stale=c.execute("SELECT id,attempts FROM documents WHERE status='processing' AND lease_until<?",(now,)).fetchall()
        for row in stale:
            status='failed' if row['attempts']>=3 else 'queued'
            c.execute('UPDATE documents SET status=?,stage=?,error=?,worker=NULL WHERE id=?',(status,'Worker lease expired','Worker stopped before completion; retry is available.',row['id']))
            history(c,row['id'],'lease_recovered',{'status':status})
        row=c.execute("SELECT id FROM documents WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
        if not row:return None
        did=row['id']
        c.execute("UPDATE documents SET status='processing',progress=1,stage='Opening document',worker=?,lease_until=?,attempts=attempts+1,error=NULL,updated=?,extraction_mode=? WHERE id=?",(worker,now+LEASE,now,config.EXTRACTION_MODE,did))
        c.execute('DELETE FROM pages WHERE document_id=?',(did,))
        history(c,did,'processing_started',{'worker':worker})
        return did

def owned(c,did,worker):
    return bool(c.execute("SELECT 1 FROM documents WHERE id=? AND worker=? AND status='processing'",(did,worker)).fetchone())

def process(did,worker):
    started=time.perf_counter(); stop=threading.Event()
    def heartbeat():
        while not stop.wait(20):
            with connect() as c:c.execute('UPDATE documents SET lease_until=? WHERE id=? AND worker=?',(time.time()+LEASE,did,worker))
    t=threading.Thread(target=heartbeat,daemon=True);t.start()
    try:
        with connect() as c: doc=dict(c.execute('SELECT * FROM documents WHERE id=?',(did,)).fetchone())
        path=config.DATA/'uploads'/(did+doc['extension']); invoices=[]; textlen=0
        for n,page in enumerate(pages(path,doc['extension'])):
            if n>=config.MAX_PAGES:raise ValueError('Page limit exceeded')
            textlen+=len(page.text)
            if textlen>config.MAX_TEXT:raise ValueError('Extracted document text exceeds configured safety limit')
            # Persist each page before extraction to retain useful evidence when AI fails.
            with connect() as c:
                if not owned(c,did,worker):raise ValueError('Worker lost job ownership')
                c.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?,?,?,?)',(did,n,page.location,page.text,page.method,json.dumps(page.warnings)))
                c.execute('UPDATE documents SET progress=?,stage=?,updated=? WHERE id=?',
                          (min(90,5+int(85*(n+1)/page.total)),f'Reading and extracting {page.location} ({n+1}/{page.total})',time.time(),did))
            found=extract(page.text,page.location)
            invoices.extend(found)
            if time.perf_counter()-started>int(os.getenv('JOB_TIMEOUT_SECONDS','14400')):raise ValueError('Job time limit exceeded')
        merged=merge_invoices(invoices)
        result={'invoices':[i.model_dump(mode='json') for i in merged], 'mode':config.EXTRACTION_MODE,
                'limitations': ['Local extraction supports labeled invoices and columnar registers; arbitrary layouts require AI mode.'] if config.EXTRACTION_MODE=='local' else []}
        with connect() as c:
            if not owned(c,did,worker):return
            c.execute("UPDATE documents SET status='completed',progress=100,stage='Finished',result=?,duration=?,updated=?,worker=NULL,lease_until=NULL,version=version+1,extraction_mode=? WHERE id=?",
                      (json.dumps(result),time.perf_counter()-started,time.time(),config.EXTRACTION_MODE,did))
            revalidate_all(c)
            history(c,did,'processing_finished',{'invoices':len(merged),'mode':config.EXTRACTION_MODE,'seconds':time.perf_counter()-started})
    except Exception as e:
        LOG.exception('Document processing failed: %s',did)
        # Do not expose network request details or credentials to the browser.
        message=str(e) if isinstance(e,ValueError) else 'Processing failed: '+type(e).__name__+'. Check file integrity and server logs, then retry.'
        with connect() as c:
            if owned(c,did,worker):
                c.execute("UPDATE documents SET status='failed',stage='Failed',error=?,duration=?,updated=?,worker=NULL,lease_until=NULL WHERE id=?",(message,time.perf_counter()-started,time.time(),did))
                history(c,did,'processing_failed',{'error':message})
    finally:stop.set();t.join(timeout=1)

def main():
    init();worker=uuid.uuid4().hex
    logging.basicConfig(level=logging.INFO)
    while True:
        did=claim(worker)
        if did:process(did,worker)
        else:time.sleep(0.4)

if __name__=='__main__':main()
