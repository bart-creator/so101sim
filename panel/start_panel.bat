@echo off
rem Starts the SO-101 control panel and opens it in the browser. Close this window to stop the panel.
rem Uses the first Python environment it finds: .venv in the repo, a venv made in the repo root, or python on PATH.
cd /d "%~dp0"
set PY=python
if exist "..\.venv\Scripts\python.exe" set PY=..\.venv\Scripts\python.exe
if exist "..\Scripts\python.exe" set PY=..\Scripts\python.exe
"%PY%" server.py
pause
