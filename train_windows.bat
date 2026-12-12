@echo off
cd /d "%~dp0"
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
python training\prepare_dataset.py %*
if errorlevel 1 (pause & exit /b 1)
python training\train_model.py
pause
