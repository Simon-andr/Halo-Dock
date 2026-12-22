@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0halo_dock.py" --google
    exit /b
)
echo Environnement Python de Halo Dock introuvable.
pause
