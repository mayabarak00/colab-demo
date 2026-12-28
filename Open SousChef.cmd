@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  start "" "http://127.0.0.1:8765"
  ".venv\Scripts\python.exe" app.py
) else if exist "..\library-scout\.venv\Scripts\python.exe" (
  start "" "http://127.0.0.1:8765"
  "..\library-scout\.venv\Scripts\python.exe" app.py
) else (
  start "" "http://127.0.0.1:8765"
  py app.py
)
pause
