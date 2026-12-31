@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  py -3.12 -m venv .venv || goto fail
  .venv\Scripts\python -m pip install -r requirements.txt || goto fail
)
start "" .venv\Scripts\pythonw.exe app.py
exit /b 0
:fail
echo Setup failed.
pause
