@echo off
REM ==== VozForge - iniciar servidor en Windows ====
cd /d "%~dp0\.."
if not exist .venv (
    echo Primero ejecuta scripts\setup.bat
    pause
    exit /b 1
)
call .venv\Scripts\python -m app
pause
