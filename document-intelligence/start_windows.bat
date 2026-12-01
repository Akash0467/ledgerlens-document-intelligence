@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.12 and select Add Python to PATH.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\ledgerlens-ready" (
  echo Installing application dependencies. An internet connection is needed on first launch.
  ".venv\Scripts\python.exe" -m pip install -r requirements-tested.txt
  if errorlevel 1 goto failed
  echo ready> ".venv\ledgerlens-ready"
)
if not exist ".env" copy ".env.example" ".env" >nul
if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" set "PATH=C:\Program Files\Tesseract-OCR;%PATH%"
echo Open http://127.0.0.1:8000 in your browser after the server starts.
echo Local demo password: demo-change-me
".venv\Scripts\python.exe" run.py
pause
exit /b
:failed
echo Setup failed. Check the error above and your internet connection.
pause
exit /b 1
