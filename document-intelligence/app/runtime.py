"""Local launcher configuration and OCR discovery, independent of application state."""
import os,re,shutil,socket
from pathlib import Path

def load_environment(path,environ=None):
    environ=os.environ if environ is None else environ
    path=Path(path);values={};duplicates=set()
    if path.exists():
        for raw in path.read_text(encoding='utf-8-sig').splitlines():
            line=raw.strip()
            if not line or line.startswith('#') or '=' not in line:continue
            key,value=line.split('=',1);key=key.strip()
            if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',key):continue
            if key in values:duplicates.add(key)
            values[key]=value.strip().strip('"').strip("'")
        for key,value in values.items():environ.setdefault(key,value)
    return sorted(duplicates)

def find_tesseract(environ=None):
    environ=os.environ if environ is None else environ
    explicit=environ.get('TESSERACT_CMD','').strip().strip('"')
    if explicit:return str(Path(explicit)) if Path(explicit).is_file() else shutil.which(explicit)
    on_path=shutil.which('tesseract')
    if on_path:return on_path
    candidates=[]
    for name in ['LOCALAPPDATA','ProgramFiles','ProgramFiles(x86)']:
        base=environ.get(name)
        if base:
            candidates.append(Path(base)/'Tesseract-OCR'/'tesseract.exe')
            if name=='LOCALAPPDATA':candidates.append(Path(base)/'Programs'/'Tesseract-OCR'/'tesseract.exe')
    return next((str(p) for p in candidates if p.is_file()),None)

def port_in_use(host,port):
    target='127.0.0.1' if host=='0.0.0.0' else host
    try:
        with socket.create_connection((target,port),timeout=.8):return True
    except OSError:return False
