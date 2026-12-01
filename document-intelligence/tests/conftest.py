import os,tempfile
os.environ['DATA_DIR']=tempfile.mkdtemp(prefix='ledgerlens-tests-')
os.environ['START_WORKER']='0'
os.environ['APP_PASSWORD']='test-password'
os.environ['EXTRACTION_MODE']='local'
import pytest
from app.db import init,connect
@pytest.fixture(autouse=True)
def clean_db():
    init()
    with connect() as c:c.execute('DELETE FROM documents')
    yield
