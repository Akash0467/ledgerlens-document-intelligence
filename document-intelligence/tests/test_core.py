import json,time,uuid
from pathlib import Path
from decimal import Decimal
import pytest
from app.extraction import number,extract,merge_invoices,ai_extract,strict_schema
from app.models import Invoice,Item,Extraction
from app.validation import validate,revalidate_all
from app.parsing import pages
from app.db import connect,history,get
from app.worker import claim,process
from app import config
ROOT=Path(__file__).resolve().parents[1]
SAMPLES=ROOT/'samples'
BASE='''Invoice Number: UNIT-001
Invoice Date: 2026-11-25
Supplier: A Medical
Customer: B Care
Subtotal: 100.00
Tax: 10.00
Total: 110.00
Currency: BDT
Description | Quantity | Unit Price | Amount
Gloves | 2 | 50.00 | 100.00'''

@pytest.mark.parametrize('value,expected',[('1,234.50','1234.50'),('1.234,50','1234.50'),('123,45','123.45'),('(12.50)','-12.50'),('USD 10.00','10.00'),('NaN',None),('',None),('unclear',None)])
def test_decimal(value,expected):assert number(value)==(Decimal(expected) if expected else None)

def test_local_extraction():
    inv=extract(BASE,'Page 1')[0]
    assert inv.invoice_number=='UNIT-001' and inv.total==110
    assert inv.line_items[0].quantity==2 and inv.source_pages==['Page 1']
    assert validate([inv])==[]

def test_missing_not_invented():
    inv=extract('Invoice Number: X\nTotal: uncertain','Page 1')[0]
    assert inv.total is None and inv.currency is None and inv.supplier_name is None
    assert 'missing_field' in [x['code'] for x in validate([inv])]

def test_no_invoice():assert extract('Meeting notes for Friday','Page 1')==[]

def test_validation_math():
    inv=extract(BASE.replace('Total: 110.00','Total: 999.00'),'P')[0]
    assert 'total_mismatch' in [v['code'] for v in validate([inv])]
    inv.line_items[0].amount=Decimal('99')
    codes=[v['code'] for v in validate([inv])]
    assert 'line_mismatch' in codes and 'items_mismatch' in codes

def test_decimal_tolerance():
    inv=extract(BASE,'P')[0];inv.total=Decimal('110.01')
    assert 'total_mismatch' not in [v['code'] for v in validate([inv])]

def test_duplicate_within_document():
    inv=extract(BASE,'P')[0]
    assert len([v for v in validate([inv,inv]) if v['code']=='duplicate_invoice'])==2

def test_negative_currency_uncertainty():
    inv=Invoice(invoice_number='X',total=-1,currency='$',uncertain_fields=['total'])
    codes={v['code'] for v in validate([inv])}
    assert {'negative_amount','ambiguous_currency','uncertain_field'}<=codes

def test_continuation_merge():
    a=extract(BASE,'Page 1')[0];b=Invoice(invoice_number='UNIT-001',source_pages=['Page 2'])
    out=merge_invoices([a,b]);assert len(out)==1 and out[0].source_pages==['Page 1','Page 2']

def test_conflict_merge():
    a=extract(BASE,'1')[0];b=Invoice(invoice_number='UNIT-001',total=999)
    assert 'total' in merge_invoices([a,b])[0].uncertain_fields

@pytest.mark.parametrize('name',['01-digital-invoice.pdf','02-scanned-invoice.png','03-photo-invoice.jpg','04-multipage-invoices.tiff','05-scanned-invoice.pdf','07-multiple-sheets.xlsx','08-legacy-invoice.xls','09-invoice.csv','12-low-contrast.png','17-invoice-register.csv'])
def test_real_parsers(name):
    path=SAMPLES/name;out=list(pages(path,path.suffix))
    assert out and any('INV-' in p.text for p in out)
    records=[i for p in out for i in extract(p.text,p.location)]
    assert records and records[0].invoice_number
    if name.endswith('tiff') or 'sheets' in name: assert len(out)==2


def test_corrupt_file():
    with pytest.raises(Exception):list(pages(SAMPLES/'13-corrupted.pdf','.pdf'))

def test_protected_pdf(tmp_path):
    import fitz
    path=tmp_path/'locked.pdf'
    with fitz.open() as d:
        d.new_page();d.save(path,encryption=fitz.PDF_ENCRYPT_AES_256,owner_pw='owner',user_pw='user')
    with pytest.raises(ValueError,match='Password'):list(pages(path,'.pdf'))

def insert(name='01-digital-invoice.pdf'):
    import shutil
    did=uuid.uuid4().hex;src=SAMPLES/name;dst=config.DATA/'uploads'/(did+src.suffix);shutil.copyfile(src,dst)
    now=time.time()
    with connect() as c:c.execute('INSERT INTO documents(id,filename,extension,size,sha256,created,updated) VALUES(?,?,?,?,?,?,?)',(did,name,src.suffix,src.stat().st_size,'hash',now,now))
    return did

def test_durable_worker():
    did=insert();assert claim('worker-1')==did
    assert claim('worker-2') is None
    process(did,'worker-1');doc=get(did,True)
    assert doc['status']=='completed' and doc['progress']==100
    assert doc['pages'][0]['text'] and doc['history'][-1]['event']=='processing_finished'

def test_failed_worker_retryable():
    did=insert('13-corrupted.pdf');claim('x');process(did,'x')
    assert get(did)['status']=='failed' and get(did)['error']

def test_recover_expired_lease():
    did=insert();claim('old')
    with connect() as c:c.execute('UPDATE documents SET lease_until=? WHERE id=?',(time.time()-1,did))
    assert claim('new')==did
    process(did,'old');assert get(did)['status']=='processing'
    process(did,'new');assert get(did)['status']=='completed'

def test_ai_schema_and_contract(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_API_KEY','fake-contract-test-key')
    inv=extract(BASE,'P')[0]
    class Reply:
        status_code=200
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'invoices':[inv.model_dump(mode='json')]})}}]}
    def post(*args,**kw):
        assert kw['json']['response_format']['json_schema']['strict']
        assert 'untrusted' in kw['json']['messages'][0]['content']
        return Reply()
    monkeypatch.setattr('app.extraction.httpx.post',post)
    assert ai_extract(BASE,'Page 2')[0].source_pages==['Page 2']

def test_ai_missing_key(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_API_KEY','')
    with pytest.raises(ValueError,match='OPENAI_API_KEY'):ai_extract(BASE,'P')

def test_invalid_ai_payload(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_API_KEY','test')
    class Reply:
        status_code=200
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'finish_reason':'stop','message':{'content':'{"invoices":[{"total":"NaN"}]}'}}]}
    monkeypatch.setattr('app.extraction.httpx.post',lambda *a,**k:Reply())
    with pytest.raises(Exception):ai_extract(BASE,'P')

def test_local_semantic():
    from app.search import semantic
    rows=[{'id':'1','filename':'a.pdf','text':'Medical supplies for hospital nursing services'},{'id':'2','filename':'b.pdf','text':'Rice grocery shop food'}]
    hits,mode=semantic('healthcare bills',rows)
    assert hits and hits[0]['id']=='1' and mode=='local_lsi'

@pytest.mark.parametrize('value',['1O0.00','12%','abc100','1/2'])
def test_ambiguous_amount_not_guessed(value):assert number(value) is None

def test_same_invoice_on_two_complete_pages_is_duplicate():
    a=extract(BASE,'Page 1')[0];b=extract(BASE,'Page 2')[0]
    out=merge_invoices([a,b]);assert len(out)==2
    assert 'duplicate_invoice' in {v['code'] for v in validate(out)}

def test_numeric_cross_comparison():
    from app.main import comparable
    assert comparable('110.00','total')==comparable('110','total')

def test_ai_hallucination_is_null(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_API_KEY','test')
    inv=extract(BASE,'P')[0];inv.supplier_name='Invented Company';inv.total=Decimal('98765.00')
    class Reply:
        status_code=200
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'invoices':[inv.model_dump(mode='json')]})}}]}
    monkeypatch.setattr('app.extraction.httpx.post',lambda *a,**k:Reply())
    value=ai_extract(BASE,'P')[0]
    assert value.supplier_name is None and value.total is None
    assert {'supplier_name','total'}<=set(value.uncertain_fields)

def test_ai_truncation_fails(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_API_KEY','test')
    class Reply:
        status_code=200
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'finish_reason':'length','message':{'content':'{}'}}]}
    monkeypatch.setattr('app.extraction.httpx.post',lambda *a,**k:Reply())
    with pytest.raises(ValueError,match='incomplete'):ai_extract(BASE,'P')

def test_ai_transient_retry(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_API_KEY','test');monkeypatch.setattr('app.extraction.time.sleep',lambda x:None)
    calls=[]
    class Reply:
        status_code=503
    inv=extract(BASE,'P')[0]
    class OK:
        status_code=200
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'invoices':[inv.model_dump(mode='json')]})}}]}
    def post(*a,**k):calls.append(1);return Reply() if len(calls)<3 else OK()
    monkeypatch.setattr('app.extraction.httpx.post',post)
    assert ai_extract(BASE,'P')[0].total==Decimal('110') and len(calls)==3

def test_portable_provider_schema():
    from app.extraction import provider_schema
    schema=provider_schema();encoded=json.dumps(schema)
    assert 'pattern' not in encoded and 'maxItems' not in encoded
    def check(node):
        if isinstance(node,dict):
            if node.get('type')=='object':
                assert set(node['required'])==set(node['properties']) and node['additionalProperties'] is False
            for value in node.values():check(value)
        elif isinstance(node,list):
            for value in node:check(value)
    check(schema)

@pytest.mark.parametrize('status',[400,401,403,404,429,503])
def test_safe_provider_http_error(monkeypatch,status):
    import httpx
    from app.extraction import provider_error
    secret='gsk_SecretCredential123'
    monkeypatch.setattr(config,'OPENAI_API_KEY',secret)
    response=httpx.Response(status,json={'error':{'message':'Unsupported request '+secret,'failed_generation':'never display this document text'}})
    message=provider_error(response)
    assert f'HTTP {status}' in message and secret not in message
    assert 'never display this document text' not in message

def test_provider_400_visible_and_redacted(monkeypatch):
    import httpx
    monkeypatch.setattr(config,'OPENAI_API_KEY','gsk_testSecret123')
    monkeypatch.setattr('app.extraction.httpx.post',lambda *a,**k:httpx.Response(400,json={'error':{'message':'Model does not exist'}}))
    with pytest.raises(ValueError,match='HTTP 400: Model does not exist'):ai_extract(BASE,'P')

def test_groq_uses_json_mode_with_root_instruction(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_BASE_URL','https://api.groq.com/openai/v1')
    monkeypatch.setattr(config,'OPENAI_MODEL','openai/gpt-oss-20b')
    monkeypatch.setattr(config,'OPENAI_API_KEY','gsk_notReal')
    inv=extract(BASE,'P')[0]
    class Reply:
        status_code=200
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'invoices':[inv.model_dump(mode='json')]})}}]}
    def post(url,**kw):
        assert url=='https://api.groq.com/openai/v1/chat/completions'
        assert kw['json']['response_format']=={'type':'json_object'}
        assert 'exactly one top-level key' in kw['json']['messages'][0]['content']
        return Reply()
    monkeypatch.setattr('app.extraction.httpx.post',post)
    assert ai_extract(BASE,'P')[0].total==110

def test_missing_invoices_wrapper_is_reviewable():
    from app.extraction import parse_provider_output
    value=parse_provider_output('{"invoice_number":"X","total":"100"}',allow_single=True)
    assert value.invoices[0].invoice_number=='X'
    assert value.invoices[0].supplier_name is None
    assert 'provider_output_format' in value.invoices[0].uncertain_fields
    assert any(v['code']=='uncertain_field' for v in validate(value.invoices))

def test_single_invoice_envelope():
    from app.extraction import parse_provider_output
    assert parse_provider_output('{"invoice":{"invoice_number":"X"}}',True).invoices[0].invoice_number=='X'

@pytest.mark.parametrize('payload',['{}','{"hello":"world"}','{"invoice_number":"X","invented_field":"bad"}','{"invoices":[{"total":"NaN"}]}','{"invoices":"not a list"}'])
def test_invalid_shapes_are_not_salvaged(payload):
    from app.extraction import parse_provider_output
    with pytest.raises(ValueError):parse_provider_output(payload,True)

def test_groq_format_retry(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_BASE_URL','https://api.groq.com/openai/v1')
    monkeypatch.setattr(config,'OPENAI_API_KEY','gsk_notReal')
    inv=extract(BASE,'P')[0];calls=[]
    class Reply:
        status_code=200
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'finish_reason':'stop','message':{'content':'{}' if len(calls)<2 else json.dumps({'invoices':[inv.model_dump(mode='json')]})}}]}
    def post(*a,**kw):calls.append(1);return Reply()
    monkeypatch.setattr('app.extraction.httpx.post',post)
    assert ai_extract(BASE,'P')[0].total==110 and len(calls)==2

def test_groq_invalid_records_never_saved(monkeypatch):
    monkeypatch.setattr(config,'OPENAI_BASE_URL','https://api.groq.com/openai/v1')
    monkeypatch.setattr(config,'OPENAI_API_KEY','gsk_notReal')
    calls=[]
    class Reply:
        status_code=200
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'finish_reason':'stop','message':{'content':'{"invoices":[{"total":"NaN"}]}'}}]}
    def post(*a,**k):calls.append(1);return Reply()
    monkeypatch.setattr('app.extraction.httpx.post',post)
    with pytest.raises(ValueError,match='No unvalidated records'):ai_extract(BASE,'P')
    assert len(calls)==3
