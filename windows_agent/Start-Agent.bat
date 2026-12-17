@echo off
cd /d "%~dp0"
start "Windows Desktop Agent" ".\.venv\Scripts\pythonw.exe" ".\gui.py"
