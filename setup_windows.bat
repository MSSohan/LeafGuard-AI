@echo off
cd /d "%~dp0"
echo === LeafGuard AI setup (Windows) ===
set "PY="
for %%V in (3.11 3.10 3.12) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PY=py -%%V"
  )
)
if not defined PY set "PY=python"
echo Using: %PY%
%PY% -m venv .venv
if errorlevel 1 (echo Could not create virtual environment. Install Python 3.10-3.12 from python.org & pause & exit /b 1)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo Setup finished. Next: run_server.bat   (or put images in data\raw and run train_windows.bat)
pause
