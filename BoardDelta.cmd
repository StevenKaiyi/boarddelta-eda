@echo off
setlocal
cd /d "%~dp0"
python -X utf8 desktop.py
if errorlevel 1 pause
