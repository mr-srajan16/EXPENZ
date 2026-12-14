@echo off
cd /d "%~dp0"
echo Starting EXPENZ — Smart Personal Finance & Expense Management System...
"%~dp0.venv\Scripts\python.exe" -m streamlit run "%~dp0app.py" --server.port 8501
pause
