@echo off
setlocal
cd /d "%~dp0"
title OrbitOps Launcher
if not exist "app.py" goto missing
if not exist "orbitops_start.py" goto missing
set "PY=venv\Scripts\python.exe"
if not exist "%PY%" set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
 echo Cannot find venv or .venv. Place the launcher in the original project folder.
 pause
 exit /b 1
)
"%PY%" -u orbitops_start.py
if errorlevel 1 pause
exit /b
:missing
echo Put both launcher files beside app.py. Extract the ZIP before running.
pause
exit /b 1
