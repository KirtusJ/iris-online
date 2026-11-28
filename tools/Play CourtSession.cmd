@echo off
python "%~dp0session.py" --package "%~dp0."
if errorlevel 1 pause
