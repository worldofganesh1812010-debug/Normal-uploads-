@echo off
setlocal
title JARVIS 2.0 - Build installer
cd /d "%~dp0"

echo [1/4] Checking PyInstaller output...
if not exist "dist\JARVIS\JARVIS.exe" (
    echo ERROR: dist\JARVIS\JARVIS.exe not found. Run BUILD.bat first.
    goto :fail
)

echo [2/4] Finding Inno Setup 6...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    echo ERROR: Inno Setup 6 not found. Install innosetup-6.x.exe, then run this again.
    goto :fail
)
echo     %ISCC%

echo [3/4] Compiling installer...
if not exist release mkdir release
if exist "release\Jarvis-Setup.exe" del /q "release\Jarvis-Setup.exe"
"%ISCC%" "Jarvis-Setup.iss"
if errorlevel 1 ( echo ERROR: Inno Setup reported an error above. & goto :fail )

echo [4/4] Checking installer...
if not exist "release\Jarvis-Setup.exe" (
    echo ERROR: Inno Setup finished but release\Jarvis-Setup.exe does not exist.
    goto :fail
)
echo.
echo ==================================================
echo   SUCCESS: %~dp0release\Jarvis-Setup.exe
echo ==================================================
pause
exit /b 0

:fail
echo.
echo INSTALLER BUILD FAILED.
pause
exit /b 1
