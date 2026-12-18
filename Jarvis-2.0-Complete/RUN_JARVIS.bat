@echo off
REM Runs JARVIS from source (for testing before building).
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" src\main.py
) else (
    python src\main.py
)
if errorlevel 1 pause
