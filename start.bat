@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [5000 Days] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [5000 Days] Failed to create .venv.
        exit /b 1
    )
    .\.venv\Scripts\python.exe -m pip install --upgrade pip
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
)

start "" "http://127.0.0.1:8770"
".venv\Scripts\python.exe" app.py -gy --model gemini-4-neon-high --host 127.0.0.1 --port 8770
endlocal
