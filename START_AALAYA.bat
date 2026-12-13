@echo off
cd /d "%~dp0"
echo Starting AALAYA — AI Property Intelligence...
py -m pip install -r requirements.txt
if errorlevel 1 (
    echo Failed to install dependencies. Ensure Python 3.10+ is installed.
    pause
    exit /b 1
)
echo Opening http://127.0.0.1:5000 ...
start "" http://127.0.0.1:5000
py app.py
pause
