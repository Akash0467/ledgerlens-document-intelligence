import asyncio,hashlib,hmac,json,os,secrets,subprocess,sys,time,uuid,zipfile,io
from contextlib import asynccontextmanager
from pathlib import Path
from collections import defaultdict,deque
from urllib.parse import urlparse
from fastapi import FastAPI,UploadFile,File,HTTPException,Request,Depends,Query
from fastapi.responses import FileResponse,JSONResponse,Response
from fastapi.staticfiles import StaticFiles
from . import config
from .db import init,connect,get,history
from .models import Login,Correction,Compare,Invoice
from .validation import revalidate_all,identity
from .search import semantic

ROOT=Path(__file__).resolve().parents[1]
secretfile=config.DATA/'session.key'
try:
    fd=os.open(secretfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(secrets.token_bytes(32))
except FileExistsError: pass
SECRET=secretfile.read_bytes()
login_attempts=defaultdict(deque)

@asynccontextmanager
async def lifespan(app):
    init();worker=None
    def spawn():return subprocess.Popen([sys.executable,'-m','app.worker'],cwd=ROOT)
    async def monitor():
        nonlocal worker
        while True:
            await asyncio.sleep(2)
            if worker is not None and worker.poll() is not None:worker=spawn()
    task=None
    if os.getenv('START_WORKER','1')=='1':
        worker=spawn();task=asyncio.create_task(monitor())
    yield
    if task:
        task.cancel()
        try:await task
        except asyncio.CancelledError:pass
    if worker:
        worker.terminate()
        try:worker.wait(timeout=5)
        except subprocess.TimeoutExpired:worker.kill();worker.wait()

app=FastAPI(title='LedgerLens Document Intelligence',version='1.0.3',lifespan=lifespan,
            description='Authenticated document ingestion, OCR, extraction, review and cross-verification.')

class TooLarge(HTTPException):
    def __init__(self):super().__init__(413,'Request exceeds batch size limit')
class BodyLimit:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        headers=dict(scope.get('headers',[]))
        try: declared=int(headers.get(b'content-length',b'0'))
        except ValueError: declared=0
        if declared>config.MAX_FILE_BYTES*5:
            return await JSONResponse({'detail':'Request exceeds batch size limit'},status_code=413)(scope,receive,send)
        total=0
        async def limited():
            nonlocal total
            msg=await receive()
            total+=len(msg.get('body',b''))
            if total>config.MAX_FILE_BYTES*5:raise TooLarge()
            return msg
        try:await self.app(scope,limited,send)
        except TooLarge:
            await JSONResponse({'detail':'Request exceeds batch size limit'},status_code=413)(scope,receive,send)
app.add_middleware(BodyLimit)

@app.middleware('http')
async def headers(request,call_next):
    if request.method in {'POST','PATCH','PUT','DELETE'}:
        origin=request.headers.get('origin')
        if origin and urlparse(origin).netloc!=request.headers.get('host'):
            return JSONResponse({'detail':'Cross-origin writes are not allowed'},status_code=403)
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='same-origin'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'"
    if request.url.path in {'/docs','/redoc'}:
        # FastAPI's generated documentation initializes its UI inline and loads
        # vendor assets from jsDelivr. Scope those allowances to docs only.
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; connect-src 'self'; worker-src blob:; object-src 'none'; frame-ancestors 'none'"
    if request.url.path.startswith('/api'):response.headers['Cache-Control']='no-store'
    return response

def require(request:Request):
    token=request.cookies.get('ledger_session','')
    try:
        timestamp,nonce,sig=token.split('.')
        expected=hmac.new(SECRET,f'{timestamp}.{nonce}'.encode(),'sha256').hexdigest()
        if not hmac.compare_digest(sig,expected) or not 0<=time.time()-int(timestamp)<43200:raise ValueError()
    except (ValueError,TypeError):raise HTTPException(401,'Please sign in')

@app.get('/api/health')
def health():return {'status':'ok'}

@app.post('/api/login')
def login(body:Login,request:Request):
    ip=request.client.host if request.client else 'unknown'
    q=login_attempts[ip];now=time.time()
    while q and q[0]<now-300:q.popleft()
    if len(q)>=10:raise HTTPException(429,'Too many attempts. Try again in five minutes.')
    q.append(now)
    if not hmac.compare_digest(body.password.encode(),config.PASSWORD.encode()):raise HTTPException(401,'Incorrect password')
    q.clear();stamp=str(int(now));nonce=secrets.token_hex(16)
    signature=hmac.new(SECRET,f'{stamp}.{nonce}'.encode(),'sha256').hexdigest()
    response=JSONResponse({'ok':True})
    response.set_cookie('ledger_session',f'{stamp}.{nonce}.{signature}',httponly=True,secure=config.PRODUCTION,samesite='strict',max_age=43200,path='/')
    return response

@app.post('/api/logout',dependencies=[Depends(require)])
def logout():
    r=JSONResponse({'ok':True});r.delete_cookie('ledger_session');return r

@app.get('/api/config',dependencies=[Depends(require)])
def configuration():
    return {'extraction_mode':config.EXTRACTION_MODE,'ai_configured':bool(config.OPENAI_API_KEY),
            'search_mode':'openai_embeddings' if os.getenv('SEARCH_MODE')=='openai' and config.OPENAI_API_KEY else 'local_lsi',
            'max_file_mb':config.MAX_FILE_BYTES//1024//1024,'max_pages':config.MAX_PAGES,
            'default_password':config.PASSWORD=='demo-change-me'}

@app.get('/api/stats',dependencies=[Depends(require)])
def stats():
    with connect() as c:
        rows=c.execute('SELECT status,count(*) n FROM documents GROUP BY status').fetchall()
        result={r['status']:r['n'] for r in rows}
        result['total']=sum(result.values())
        result['average_seconds']=c.execute('SELECT avg(duration) FROM documents WHERE duration IS NOT NULL').fetchone()[0]
        result['pages']=c.execute('SELECT count(*) FROM pages').fetchone()[0]
        return result


def signature_ok(path,ext):
    with open(path,'rb') as f:header=f.read(16)
    if ext=='.pdf':return header.startswith(b'%PDF-')
    if ext=='.xlsx':return header.startswith(b'PK')
    if ext=='.xls':return header.startswith(bytes.fromhex('D0CF11E0A1B11AE1'))
    if ext=='.png':return header.startswith(b'\x89PNG\r\n\x1a\n')
    if ext in {'.jpg','.jpeg'}:return header.startswith(b'\xff\xd8\xff')
    if ext in {'.tif','.tiff'}:return header.startswith((b'II*\x00',b'MM\x00*'))
    return b'\x00' not in header

@app.post('/api/documents',status_code=202,dependencies=[Depends(require)])
async def upload(files:list[UploadFile]=File(...)):
    if not 1<=len(files)<=20:raise HTTPException(400,'Upload between 1 and 20 files per batch')
    accepted=[];errors=[]
    for file in files:
        name=Path((file.filename or '').replace('\\','/')).name[:200]
        ext=Path(name).suffix.lower();did=uuid.uuid4().hex
        path=config.DATA/'uploads'/(did+ext)
        try:
            if ext not in config.ALLOWED:raise ValueError('Unsupported file type')
            size=0;digest=hashlib.sha256()
            with open(path,'xb') as dst:
                while chunk:=await file.read(1024*1024):
                    size+=len(chunk)
                    if size>config.MAX_FILE_BYTES:raise ValueError('File exceeds upload size limit')
                    digest.update(chunk);dst.write(chunk)
            if not size:raise ValueError('Empty file')
            if not signature_ok(path,ext):raise ValueError('File signature does not match its extension')
            now=time.time()
            with connect() as c:
                duplicates=[r['id'] for r in c.execute('SELECT id FROM documents WHERE sha256=?',(digest.hexdigest(),))]
                c.execute('INSERT INTO documents(id,filename,extension,size,sha256,created,updated) VALUES(?,?,?,?,?,?,?)',(did,name,ext,size,digest.hexdigest(),now,now))
                history(c,did,'uploaded',{'filename':name,'duplicate_file_ids':duplicates})
            accepted.append({'id':did,'filename':name,'duplicate_file_ids':duplicates})
        except ValueError as e:
            path.unlink(missing_ok=True);errors.append({'filename':name,'error':str(e)})
        finally:await file.close()
    return {'documents':accepted,'errors':errors}

@app.get('/api/documents',dependencies=[Depends(require)])
def documents(q:str=Query('',max_length=300),status:str='',mode:str='keyword',offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=100)):
    with connect() as c:
        rows=c.execute('SELECT d.*,coalesce((SELECT group_concat(substr(text,1,10000),char(10)) FROM pages WHERE document_id=d.id),\'\') AS text FROM documents d ORDER BY created DESC').fetchall()
    records=[]
    for r in rows:
        d=dict(r)
        if status and d['status']!=status:continue
        if d['result']:d['text']+=' '+d['result']
        records.append(d)
    provider='keyword'
    if q:
        if mode=='semantic':
            try:records,provider=semantic(q,records)
            except Exception:raise HTTPException(502,'Semantic search provider failed. Try keyword search or check server configuration.')
        else:records=[r for r in records if q.casefold() in (r['filename']+' '+r['text']).casefold()]
    total=len(records);items=[]
    for d in records[offset:offset+limit]:
        result=json.loads(d['result']) if d['result'] else None
        issues=json.loads(d['validation']) if d['validation'] else []
        items.append({k:d[k] for k in ['id','filename','extension','size','status','progress','stage','created','updated','error','duration','version','extraction_mode']} | {'invoice_count':len(result['invoices']) if result else 0,'issue_count':len(issues),'score':d.get('score')})
    return {'items':items,'total':total,'provider':provider,'offset':offset,'limit':limit}

@app.get('/api/documents/{did}',dependencies=[Depends(require)])
def detail(did:str):
    d=get(did)
    if not d:raise HTTPException(404,'Document not found')
    with connect() as c:
        d['pages']=[{**dict(r),'warnings':json.loads(r['warnings'])} for r in c.execute('SELECT ordinal,location,method,warnings,length(text) AS characters FROM pages WHERE document_id=? ORDER BY ordinal',(did,))]
        d['history']=[{**dict(r),'details':json.loads(r['details'])} for r in c.execute('SELECT at,event,details FROM history WHERE document_id=? ORDER BY id',(did,))]
    return d

@app.get('/api/documents/{did}/text',dependencies=[Depends(require)])
def text(did:str,page:int=Query(0,ge=0)):
    with connect() as c:r=c.execute('SELECT text,location FROM pages WHERE document_id=? AND ordinal=?',(did,page)).fetchone()
    if not r:raise HTTPException(404,'Page not found')
    return dict(r)

@app.get('/api/documents/{did}/original',dependencies=[Depends(require)])
def original(did:str):
    d=get(did)
    if not d:raise HTTPException(404,'Document not found')
    return FileResponse(config.DATA/'uploads'/(d['id']+d['extension']),filename=d['filename'],media_type='application/octet-stream')

@app.get('/api/documents/{did}/preview',dependencies=[Depends(require)])
def preview(did:str,page:int=Query(0,ge=0)):
    from PIL import Image,ImageOps
    import fitz
    d=get(did)
    if not d:raise HTTPException(404,'Document not found')
    path=config.DATA/'uploads'/(d['id']+d['extension'])
    try:
        if d['extension']=='.pdf':
            with fitz.open(path) as pdf:
                if page>=len(pdf):raise HTTPException(404,'Page not found')
                rect=pdf[page].rect;scale=min(1.5,1600/max(rect.width,rect.height))
                content=pdf[page].get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False).tobytes('png')
        elif d['extension'] in {'.png','.jpg','.jpeg','.tiff','.tif'}:
            with Image.open(path) as im:
                im.seek(page);im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((1600,1600));out=io.BytesIO();im.save(out,'PNG');content=out.getvalue()
        else:raise HTTPException(415,'Spreadsheet previews are available as extracted text')
    except HTTPException:raise
    except Exception:raise HTTPException(422,'Cannot preview this file')
    return Response(content,media_type='image/png')

@app.get('/api/documents/{did}/export',dependencies=[Depends(require)])
def export(did:str):
    d=get(did)
    if not d or not d['result']:raise HTTPException(404,'Results unavailable')
    return Response(json.dumps({'document':d['filename'],'result':d['result'],'validation':d['validation']},indent=2),media_type='application/json',headers={'Content-Disposition':f'attachment; filename="{did}.json"'})

@app.patch('/api/documents/{did}',dependencies=[Depends(require)])
def correction(did:str,body:Correction):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT * FROM documents WHERE id=?',(did,)).fetchone()
        if not row:raise HTTPException(404,'Document not found')
        if row['status'] not in {'completed','needs_review'}:raise HTTPException(409,'Only finished documents can be corrected')
        if row['version']!=body.version:raise HTTPException(409,'This document changed. Reload before saving.')
        result=json.loads(row['result']);before=result['invoices']
        result['invoices']=[i.model_dump(mode='json') for i in body.invoices]
        c.execute('UPDATE documents SET result=?,version=version+1,updated=? WHERE id=?',(json.dumps(result),time.time(),did))
        c.execute('DELETE FROM vectors WHERE document_id=?',(did,))
        history(c,did,'manual_correction',{'note':body.note,'before':before,'after':result['invoices']})
        revalidate_all(c)
    return detail(did)

@app.post('/api/documents/{did}/retry',dependencies=[Depends(require)])
def retry(did:str):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT status FROM documents WHERE id=?',(did,)).fetchone()
        if not r:raise HTTPException(404,'Document not found')
        if r['status'] in {'processing','queued'}:raise HTTPException(409,'Document is already queued or processing')
        c.execute("UPDATE documents SET status='queued',progress=0,stage='Queued for reprocessing',error=NULL,result=NULL,validation=NULL,version=version+1,updated=? WHERE id=?",(time.time(),did))
        c.execute('DELETE FROM vectors WHERE document_id=?',(did,))
        history(c,did,'reprocessing_requested',{})
        revalidate_all(c)
    return {'status':'queued'}

def comparable(value,field=''):
    from decimal import Decimal,InvalidOperation
    if isinstance(value,list):return [comparable(v) for v in value]
    if isinstance(value,dict):return {k:comparable(v,k) for k,v in value.items() if k!='source_pages'}
    if field in {'subtotal','tax','total','quantity','unit_price','amount'} and value is not None:
        try:return str(Decimal(str(value)).normalize())
        except InvalidOperation:return value
    return value

@app.post('/api/compare',dependencies=[Depends(require)])
def compare(body:Compare):
    records=[]
    for did in dict.fromkeys(body.document_ids):
        d=get(did)
        if not d:raise HTTPException(404,'Document not found')
        if not d['result'] or d['status'] not in {'completed','needs_review'}:raise HTTPException(409,'All selected documents must finish processing first')
        records.append(d)
    if len(records)<2:raise HTTPException(400,'Select at least two distinct documents')
    keys={}
    for d in records:
        for inv in d['result']['invoices']:
            ident=identity(Invoice.model_validate(inv))
            if ident:keys.setdefault(ident,[]).append({'document_id':d['id'],'filename':d['filename'],'invoice':inv})
    output=[]
    fields=['invoice_date','supplier_name','customer_name','currency','subtotal','tax','total','line_items']
    for ident,matches in keys.items():
        diffs=[]
        for f in fields:
            values=[m['invoice'].get(f) for m in matches]
            if len({json.dumps(comparable(v,f),sort_keys=True) for v in values})>1:diffs.append({'field':f,'values':values})
        absent=[d['filename'] for d in records if d['id'] not in {m['document_id'] for m in matches}]
        output.append({'invoice_number':matches[0]['invoice']['invoice_number'],'matches':matches,'differences':diffs,'missing_from':absent,'status':'mismatch' if diffs or absent else 'matched'})
    return {'records':output,'note':'Records are joined by normalized invoice number and supplier. Different/unknown suppliers remain separate for manual review.'}

if (ROOT/'frontend/dist').exists():app.mount('/',StaticFiles(directory=ROOT/'frontend/dist',html=True),name='frontend')
