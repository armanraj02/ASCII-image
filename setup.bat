@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Ready. Open run.bat to launch ASCII EYES.
exit /b 0
:failed
echo Setup failed. Check Python 3.11 and your internet connection.
pause
exit /b 1

