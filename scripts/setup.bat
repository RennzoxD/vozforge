@echo off
REM ==== VozForge - instalacion en Windows (doble clic o desde la terminal) ====
setlocal
cd /d "%~dp0\.."

REM Elegimos la mejor version de Python disponible (3.12 > 3.11 > la que haya)
set "PY=python"
where py >nul 2>nul || goto :have_python
set "PY=py -3"
py -3.11 -c "import sys" >nul 2>nul && set "PY=py -3.11"
py -3.12 -c "import sys" >nul 2>nul && set "PY=py -3.12"
:have_python

echo [1/3] Creando entorno virtual con %PY% ...
if not exist .venv %PY% -m venv .venv
if not exist .venv\Scripts\python.exe goto :error

echo [2/3] Instalando dependencias...
.venv\Scripts\python -m pip install --upgrade pip >nul
.venv\Scripts\python -m pip install -r requirements-dev.txt
if errorlevel 1 goto :error

echo [3/3] Preparando configuracion...
if not exist .env copy .env.example .env >nul

echo.
echo  Listo. Ejecuta scripts\run.bat para iniciar VozForge.
echo  (Opcional) Pega tu FISH_API_KEY en el archivo .env
pause
exit /b 0

:error
echo.
echo  Algo fallo. Revisa que Python 3.11+ este instalado: https://www.python.org/downloads/
echo  (marca "Add python.exe to PATH" durante la instalacion)
pause
exit /b 1
