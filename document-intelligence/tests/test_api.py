import json,uuid,time
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.worker import claim,process
from app.db import connect,get
from .test_core import SAMPLES
@pytest.fixture
def client():
    with TestClient(app) as c:
        assert c.post('/api/login',json={'password':'test-password'}).status_code==200
        yield c

def upload(client,name):
    path=SAMPLES/name
    with path.open('rb') as f:r=client.post('/api/documents',files={'files':(name,f)})
    assert r.status_code==202
    return r.json()['documents'][0]['id']

def work(did):
    assert claim('test')==did;process(did,'test')

def test_authentication():
    with TestClient(app) as c:
        assert c.get('/api/documents').status_code==401
        assert c.get('/api/health').status_code==200
        assert c.post('/api/login',json={'password':'wrong'}).status_code==401

def test_upload_review_correct_search_export(client):
    did=upload(client,'10-incorrect-total.pdf');work(did)
    d=client.get('/api/documents/'+did).json()
    assert d['status']=='needs_review'
    assert client.get('/api/documents/'+did+'/text').json()['text']
    assert client.get('/api/documents/'+did+'/preview').headers['content-type']=='image/png'
    assert client.get('/api/documents/'+did+'/original').status_code==200
    inv=d['result']['invoices'];inv[0]['total']='110.00'
    body={'version':d['version'],'invoices':inv,'note':'Verified against source.'}
    r=client.patch('/api/documents/'+did,json=body)
    assert r.status_code==200 and r.json()['status']=='completed'
    assert client.patch('/api/documents/'+did,json=body).status_code==409
    assert client.get('/api/documents?q=Northstar').json()['total']==1
    assert client.get('/api/documents?q=healthcare&mode=semantic').json()['total']==1
    assert client.get('/api/documents/'+did+'/export').json()['result']['invoices'][0]['total']=='110.00'
    history=client.get('/api/documents/'+did).json()['history']
    assert history[-1]['event']=='manual_correction'

def test_failed_job_reprocess(client):
    did=upload(client,'13-corrupted.pdf');work(did)
    assert get(did)['status']=='failed'
    assert client.post('/api/documents/'+did+'/retry').status_code==200
    assert get(did)['status']=='queued'
    assert client.post('/api/documents/'+did+'/retry').status_code==409

def test_cross_pdf_excel_and_duplicates(client):
    a=upload(client,'15-duplicate-original.pdf');work(a)
    b=upload(client,'16-duplicate-copy.xlsx');work(b)
    assert get(a)['status']=='needs_review' and get(b)['status']=='needs_review'
    r=client.post('/api/compare',json={'document_ids':[a,b]})
    assert r.status_code==200 and r.json()['records'][0]['status']=='matched'
    d=client.get('/api/documents/'+b).json();inv=d['result']['invoices'];inv[0]['total']='200.00'
    client.patch('/api/documents/'+b,json={'version':d['version'],'invoices':inv,'note':'Mismatch test'})
    r=client.post('/api/compare',json={'document_ids':[a,b]}).json()
    assert r['records'][0]['status']=='mismatch'
    assert r['records'][0]['differences'][0]['field']=='total'

def test_pdf_pdf_and_missing_record(client):
    a=upload(client,'01-digital-invoice.pdf');work(a)
    b=upload(client,'06-multiple-invoices.pdf');work(b)
    records=client.post('/api/compare',json={'document_ids':[a,b]}).json()['records']
    assert len(records)==3 and all(r['missing_from'] for r in records)

def test_reject_extension_signature_traversal(client):
    assert client.post('/api/documents',files={'files':('evil.exe',b'anything')}).json()['errors']
    assert client.post('/api/documents',files={'files':('pretend.png',b'%PDF-1.4')}).json()['errors']
    r=client.post('/api/documents',files={'files':('../../foo.csv',b'invoice_number,total\nA,100')})
    assert r.json()['documents'][0]['filename']=='foo.csv'

def test_csrf(client):
    assert client.post('/api/logout',headers={'Origin':'https://evil.example'}).status_code==403

def test_upload_limits(client,monkeypatch):
    from app import config
    monkeypatch.setattr(config,'MAX_FILE_BYTES',20)
    r=client.post('/api/documents',files={'files':('big.csv',b'x'*1000)})
    assert r.status_code==413

def test_no_invalid_infinity(client):
    did=upload(client,'01-digital-invoice.pdf');work(did)
    d=get(did);values=d['result']['invoices'];values[0]['total']='Infinity'
    assert client.patch('/api/documents/'+did,json={'version':d['version'],'invoices':values,'note':'Test'}).status_code==422

def test_pagination_stats_and_not_found(client):
    for n in ['01-digital-invoice.pdf','09-invoice.csv']:upload(client,n)
    assert client.get('/api/documents?limit=1').json()['total']==2
    assert client.get('/api/documents?limit=1&offset=1').json()['items']
    assert client.get('/api/stats').json()['queued']==2
    assert client.get('/api/documents/absent').status_code==404

def test_empty_files(client):
    assert client.post('/api/documents',files={'files':('empty.csv',b'')}).json()['errors']

def test_security_headers_and_logout(client):
    r=client.get('/api/config');assert r.headers['x-content-type-options']=='nosniff'
    assert 'OPENAI_API_KEY' not in r.text
    assert client.post('/api/logout').status_code==200
    assert client.get('/api/config').status_code==401

def test_per_file_limit_within_batch_budget(client,monkeypatch):
    from app import config
    monkeypatch.setattr(config,'MAX_FILE_BYTES',1024)
    r=client.post('/api/documents',files={'files':('oversize.csv',b'x'*2048)})
    assert r.status_code==202 and r.json()['errors'][0]['error']=='File exceeds upload size limit'
    assert not r.json()['documents']

def test_streaming_body_limit(client,monkeypatch):
    from app import config
    monkeypatch.setattr(config,'MAX_FILE_BYTES',1024)
    r=client.post('/api/login',content=(b'x'*2048 for _ in range(4)),headers={'Content-Type':'application/json'})
    assert r.status_code==413
