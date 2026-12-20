@echo off
cd /d "%~dp0"
echo Open http://127.0.0.1:5173
if exist "..\backend\venv\Scripts\python.exe" (
 "..\backend\venv\Scripts\python.exe" serve.py
) else (
 py -3 serve.py
 if errorlevel 1 python serve.py
)
pause
