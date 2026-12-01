"""Cross-platform local launcher. Reads .env without displaying secrets."""
import os,sys
from pathlib import Path
from app.runtime import load_environment,find_tesseract,port_in_use
ROOT=Path(__file__).resolve().parent

def main():
    os.chdir(ROOT)
    duplicates=load_environment(ROOT/'.env')
    if duplicates:print('Repeated settings found; last .env value used for: '+', '.join(duplicates))
    if not (ROOT/'frontend/dist/app.js').exists():
        sys.exit('Frontend build missing. Run npm ci then npm run build inside frontend.')
    try:import uvicorn
    except ImportError:sys.exit('Install dependencies first: python -m pip install -r requirements-tested.txt')
    host=os.getenv('HOST','127.0.0.1');port=int(os.getenv('PORT','8000'))
    if port_in_use(host,port):
        sys.exit(f'Port {port} already has a server. Close the OLD app server window (Ctrl+C and wait for shutdown), then start this app once. Your documents stay saved.')
    ocr=find_tesseract()
    if ocr:
        os.environ['TESSERACT_CMD']=ocr
        print('Tesseract OCR engine found.')
    else:print('OCR engine not found. Install Tesseract or set TESSERACT_CMD in .env. Digital PDFs and spreadsheets remain available.')
    print(f'LedgerLens: http://127.0.0.1:{port} (keep this terminal open; open the address in your browser)')
    uvicorn.run('app.main:app',host=host,port=port,proxy_headers=False)

if __name__=='__main__':main()
