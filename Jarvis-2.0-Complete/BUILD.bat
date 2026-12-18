@echo off
setlocal EnableDelayedExpansion
title JARVIS 2.0 - Build
cd /d "%~dp0"
set "ROOT=%~dp0"
set "MODEL=models\vosk-model-small-en-in-0.4"

echo ==================================================
echo   JARVIS 2.0 - offline build
echo ==================================================

echo [1/8] Checking Python...
where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python not found. Install python-3.11.9-amd64.exe and tick "Add python.exe to PATH".
    goto :fail
)
python -c "import sys,struct; v=sys.version_info; ok=(v.major,v.minor)==(3,11) and struct.calcsize('P')==8; print('    Python',sys.version.split()[0], '64-bit' if struct.calcsize('P')==8 else '32-bit'); sys.exit(0 if ok else 1)"
if errorlevel 1 (
    echo ERROR: Python 3.11 64-bit is required. The included wheels are for Python 3.11 64-bit only.
    goto :fail
)

echo [2/8] Checking folders...
for %%F in (src assets models offline_wheels) do (
    if not exist "%%F\" ( echo ERROR: Missing folder %%F & goto :fail )
)
for %%F in (main.py config.py voice_engine.py command_handler.py visualizer.py system_utils.py) do (
    if not exist "src\%%F" ( echo ERROR: Missing src\%%F & goto :fail )
)

echo [3/8] Checking Vosk model...
if not exist "%MODEL%\conf\model.conf" (
    echo ERROR: Model is missing or nested wrongly.
    echo        This file must exist: %ROOT%%MODEL%\conf\model.conf
    echo        If you see %MODEL%\vosk-model-small-en-in-0.4\conf, move the inner files up one level.
    goto :fail
)
if not exist "%MODEL%\am\final.mdl" ( echo ERROR: %MODEL%\am\final.mdl missing & goto :fail )

echo [4/8] Creating virtual environment...
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 ( echo ERROR: Could not create .venv & goto :fail )
)
set "PY=%ROOT%.venv\Scripts\python.exe"

echo [5/8] Installing packages from offline_wheels (no internet)...
"%PY%" -m pip install --no-index --find-links=offline_wheels -r requirements.txt
if errorlevel 1 (
    echo ERROR: A required wheel is missing from offline_wheels. Read the pip message above:
    echo        it names the exact package. Download that .whl for cp311 win_amd64 and add it.
    goto :fail
)

echo [6/8] Testing imports...
"%PY%" -c "import vosk, pyaudio, pyttsx3, win32com.client, comtypes, tkinter; print('    All imports OK')"
if errorlevel 1 ( echo ERROR: Import test failed. & goto :fail )

echo [7/8] Running PyInstaller (onedir)...
if exist "dist\JARVIS" rmdir /s /q "dist\JARVIS"
"%PY%" -m PyInstaller --noconfirm --clean --windowed --onedir ^
  --name JARVIS ^
  --icon assets\jarvis_icon.ico ^
  --paths src ^
  --add-data "models;models" ^
  --add-data "assets;assets" ^
  --hidden-import pyttsx3.drivers ^
  --hidden-import pyttsx3.drivers.sapi5 ^
  --hidden-import win32com.client ^
  --hidden-import pythoncom ^
  --collect-all vosk ^
  --workpath build --distpath dist ^
  src\main.py
if errorlevel 1 ( echo ERROR: PyInstaller failed. See messages above. & goto :fail )

echo [8/8] Checking output...
if not exist "dist\JARVIS\JARVIS.exe" ( echo ERROR: dist\JARVIS\JARVIS.exe was not created. & goto :fail )
if not exist "dist\JARVIS\_internal\models\vosk-model-small-en-in-0.4\conf\model.conf" (
    echo ERROR: Model was not copied into the build.
    goto :fail
)

echo.
echo ==================================================
echo   SUCCESS: dist\JARVIS\JARVIS.exe
echo   Test it, then run BUILD_INSTALLER_OFFLINE.bat
echo ==================================================
pause
exit /b 0

:fail
echo.
echo BUILD FAILED. Nothing in src, models or assets was changed.
pause
exit /b 1
