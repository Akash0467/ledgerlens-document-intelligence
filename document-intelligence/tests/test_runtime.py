from pathlib import Path
from app.runtime import load_environment,find_tesseract,port_in_use

def test_dotenv_duplicates_last_value(tmp_path):
    p=tmp_path/'.env';p.write_text('EXTRACTION_MODE=local\nEXTRACTION_MODE=openai\nOPENAI_API_KEY=private-test\n# comment\n')
    values={};assert load_environment(p,values)==['EXTRACTION_MODE']
    assert values=={'EXTRACTION_MODE':'openai','OPENAI_API_KEY':'private-test'}

def test_exported_environment_precedence(tmp_path):
    p=tmp_path/'.env';p.write_text('EXTRACTION_MODE=openai\n')
    values={'EXTRACTION_MODE':'local'};load_environment(p,values)
    assert values['EXTRACTION_MODE']=='local'

def test_missing_env(tmp_path):assert load_environment(tmp_path/'missing',{})==[]

def test_explicit_ocr_executable(tmp_path):
    p=tmp_path/'tesseract.exe';p.touch()
    assert find_tesseract({'TESSERACT_CMD':str(p)})==str(p)

def test_windows_per_user_ocr_detection(tmp_path,monkeypatch):
    monkeypatch.setattr('app.runtime.shutil.which',lambda x:None)
    p=tmp_path/'Tesseract-OCR/tesseract.exe';p.parent.mkdir();p.touch()
    assert find_tesseract({'LOCALAPPDATA':str(tmp_path)})==str(p)

def test_windows_programfiles_ocr_detection(tmp_path,monkeypatch):
    monkeypatch.setattr('app.runtime.shutil.which',lambda x:None)
    p=tmp_path/'Tesseract-OCR/tesseract.exe';p.parent.mkdir();p.touch()
    assert find_tesseract({'ProgramFiles':str(tmp_path)})==str(p)

def test_missing_explicit_ocr_is_not_silently_replaced(monkeypatch):
    monkeypatch.setattr('app.runtime.shutil.which',lambda x:None)
    assert find_tesseract({'TESSERACT_CMD':'nonexistent-test-binary'}) is None

def test_port_preflight():
    import socket
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));sock.listen(1)
        assert port_in_use('127.0.0.1',sock.getsockname()[1])
