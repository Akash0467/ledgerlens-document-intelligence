import os
from pathlib import Path
os.umask(0o077)
DATA = Path(os.getenv('DATA_DIR', './data')).resolve()
DATA.mkdir(parents=True, exist_ok=True)
(DATA / 'uploads').mkdir(exist_ok=True)
DB = DATA / 'documents.sqlite3'
MAX_FILE_BYTES = int(os.getenv('MAX_FILE_MB', '100')) * 1024 * 1024
MAX_PAGES = int(os.getenv('MAX_PAGES', '1200'))
MAX_CELLS = int(os.getenv('MAX_CELLS', '1000000'))
MAX_TEXT = int(os.getenv('MAX_TEXT_CHARS', '20000000'))
ALLOWED = {'.pdf','.jpg','.jpeg','.png','.tif','.tiff','.xlsx','.xls','.csv'}
EXTRACTION_MODE = os.getenv('EXTRACTION_MODE', 'local')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
OPENAI_MODEL = os.getenv('OPENAI_MODEL', 'gpt-4.1-mini')
OPENAI_BASE_URL = os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
PASSWORD = os.getenv('APP_PASSWORD', 'demo-change-me')
PRODUCTION = os.getenv('APP_ENV') == 'production'
if PRODUCTION and (PASSWORD == 'demo-change-me' or len(PASSWORD) < 12):
    raise RuntimeError('Set APP_PASSWORD to a unique password of at least 12 characters.')
