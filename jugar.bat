@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" snake-v6.py
) else (
    python snake-v6.py
)
if errorlevel 1 pause
