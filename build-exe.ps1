$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Environnement .venv introuvable.' }
& $python -m PyInstaller --noconfirm --clean --onefile --windowed --name 'Halo Dock' `
    --add-data 'windows_media.ps1;.' --collect-submodules pycaw `
    --collect-submodules comtypes --collect-submodules google_auth_oauthlib `
    --collect-submodules google.auth --collect-submodules winrt 'halo_dock.py'
if ($LASTEXITCODE -ne 0) { throw 'Echec de la creation de l executable.' }
