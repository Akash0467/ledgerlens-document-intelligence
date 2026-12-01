"""Measure the real REST API and worker against synthetic labeled documents.
Uses an isolated temporary data directory; never touches your workspace data.
"""
import json,os,socket,subprocess,sys,tempfile,time,csv,platform
from decimal import Decimal,InvalidOperation
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]
FIELDS=['invoice_number','invoice_date','supplier_name','customer_name','subtotal','tax','total','currency']
def canon(value,field):
    if value is None:return None
    if field in {'subtotal','tax','total','quantity','unit_price','amount'}:
        try:return str(Decimal(str(value)).normalize())
        except InvalidOperation:pass
    return str(value).strip().casefold()
def items(value):return [{k:canon(v,k) for k,v in x.items()} for x in value]
def main():
    labels=json.loads((ROOT/'evaluation/labels.json').read_text())
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    with tempfile.TemporaryDirectory(prefix='ledgerlens-eval-') as td:
        env={**os.environ,'DATA_DIR':td,'APP_PASSWORD':'evaluation-password','START_WORKER':'1','EXTRACTION_MODE':'local','SEARCH_MODE':'local'}
        with (ROOT/'evaluation/server-log.txt').open('w') as log:
            server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
            try:
                with httpx.Client(base_url=base,timeout=60,trust_env=False) as client:
                    for _ in range(100):
                        try:
                            if client.get('/api/health').status_code==200:break
                        except httpx.TransportError:pass
                        time.sleep(.2)
                    else:raise RuntimeError('Evaluation server failed to start')
                    client.post('/api/login',json={'password':'evaluation-password'}).raise_for_status()
                    rows=[];correct=0;count=0;presentcorrect=0;presentcount=0;itemcorrect=0;itemcount=0
                    start=time.perf_counter()
                    for label in labels:
                        path=ROOT/'samples'/label['file'];t=time.perf_counter()
                        with path.open('rb') as f:r=client.post('/api/documents',files={'files':(path.name,f)})
                        r.raise_for_status();did=r.json()['documents'][0]['id']
                        for _ in range(1500):
                            d=client.get('/api/documents/'+did).json()
                            if d['status'] not in {'queued','processing'}:break
                            time.sleep(.1)
                        else:raise RuntimeError('Timed out '+path.name)
                        extracted=d['result']['invoices'] if d['result'] else []
                        ec={x.get('invoice_number'):x for x in extracted}
                        file_correct=0;file_count=0
                        for expected in label['invoices']:
                            actual=ec.get(expected['invoice_number'],{})
                            for field in FIELDS:
                                ok=canon(actual.get(field),field)==canon(expected.get(field),field)
                                count+=1;correct+=int(ok);file_count+=1;file_correct+=int(ok)
                                if expected.get(field) is not None:presentcount+=1;presentcorrect+=int(ok)
                            itemcount+=1;itemcorrect+=int(items(actual.get('line_items',[]))==items(expected['line_items']))
                        rows.append({'file':path.name,'expected_success':label['expect_success'],'status':d['status'],
                                     'expected_invoices':len(label['invoices']),'actual_invoices':len(extracted),
                                     'correct_scalar_fields':file_correct,'scalar_fields':file_count,
                                     'processing_seconds':round(d['duration'] or 0,4),'end_to_end_seconds':round(time.perf_counter()-t,4),
                                     'issue_codes':sorted({x['code'] for x in (d['validation'] or [])}),
                                     'invoices':extracted})
                        print(path.name,d['status'],f'{file_correct}/{file_count}',flush=True)
                    duration=time.perf_counter()-start
                    print('Running 1000-page performance fixture…',flush=True)
                    path=ROOT/'samples/scale-1000-pages.pdf';t=time.perf_counter()
                    with path.open('rb') as f:did=client.post('/api/documents',files={'files':(path.name,f)}).json()['documents'][0]['id']
                    for _ in range(3000):
                        d=client.get('/api/documents/'+did).json()
                        if d['status'] not in {'queued','processing'}:break
                        time.sleep(.2)
                    scale={'pages':len(d.get('pages',[])),'status':d['status'],'seconds':round(time.perf_counter()-t,4),'processing_seconds':d.get('duration'),'invoices':len(d['result']['invoices']) if d['result'] else 0}
                    healthy=[r for r in rows if r['expected_success']];success=sum(r['status'] in {'completed','needs_review'} for r in healthy)
                    report={'generated_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'python':platform.python_version(),
                            'extraction_mode':'local','ai_provider_evaluation':'NOT RUN: no provider credential supplied. Provider contracts are mocked in automated tests.',
                            'dataset':'17 synthetic labeled fixtures generated by scripts/make_samples.py. Not representative of unseen production invoice layouts.',
                            'fixture_count':len(rows),'healthy_document_count':len(healthy),'healthy_success_count':success,
                            'document_success_rate':success/len(healthy),'document_failure_rate':1-success/len(healthy),
                            'all_fixture_failure_rate':sum(r['status']=='failed' for r in rows)/len(rows),
                            'expected_corrupt_failures_detected':sum(not r['expected_success'] and r['status']=='failed' for r in rows),
                            'scalar_exact_match_accuracy':correct/count if count else None,'scalar_fields':count,'correct_scalar_fields':correct,
                            'non_null_field_accuracy':presentcorrect/presentcount if presentcount else None,
                            'line_item_record_exact_match_accuracy':itemcorrect/itemcount if itemcount else None,'line_item_records':itemcount,
                            'invoice_count_correct_files':sum(r['expected_invoices']==r['actual_invoices'] for r in rows),
                            'total_end_to_end_seconds':round(duration,4),'average_processing_seconds':sum(r['processing_seconds'] for r in healthy)/len(healthy),
                            'scale_test':scale,'files':rows}
                    (ROOT/'evaluation/metrics.json').write_text(json.dumps(report,indent=2))
                    with (ROOT/'evaluation/metrics.csv').open('w',newline='') as f:
                        columns=[k for k in rows[0] if k not in ['invoices','issue_codes']];w=csv.DictWriter(f,fieldnames=columns,lineterminator="\n");w.writeheader();w.writerows([{k:r[k] for k in columns} for r in rows])
            finally:
                server.terminate()
                try:server.wait(timeout=10)
                except subprocess.TimeoutExpired:server.kill();server.wait()
    print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2))
if __name__=='__main__':main()
