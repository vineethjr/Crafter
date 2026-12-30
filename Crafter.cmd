@echo off
cd /d "%~dp0"
set "PY=pythonw.exe"
if exist "%LocalAppData%\Programs\Python\Python313\pythonw.exe" set "PY=%LocalAppData%\Programs\Python\Python313\pythonw.exe"
if exist ".venv\Scripts\pythonw.exe" set "PY=.venv\Scripts\pythonw.exe"
start "" "%PY%" crafter.py
