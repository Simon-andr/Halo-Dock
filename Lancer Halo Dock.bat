@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto use_venv
python -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto use_python
py -3 -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto use_py
echo Python avec Tkinter est introuvable.
echo Installez Python depuis https://www.python.org/downloads/windows/
echo Cochez Add Python to PATH pendant l'installation.
pause
exit /b 1

:use_venv
".venv\Scripts\python.exe" halo_dock.py
if errorlevel 1 pause
exit /b

:use_python
python halo_dock.py
if errorlevel 1 pause
exit /b

:use_py
py -3 halo_dock.py
if errorlevel 1 pause
