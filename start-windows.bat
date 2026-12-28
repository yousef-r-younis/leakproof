@echo off
cd /d "%~dp0"
python -c "import cryptography" 2>nul || pip install cryptography
start "" http://localhost:8000
python app.py
pause
