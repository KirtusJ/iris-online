@echo off
python "%~dp0session.py" --package "%~dp0." --level Blacklights
if errorlevel 1 pause
