$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$compiler = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $compiler) { throw 'Inno Setup 6 introuvable.' }
& (Join-Path $PSScriptRoot 'build-exe.ps1')
& $compiler (Join-Path $PSScriptRoot 'halo-dock.iss')
if ($LASTEXITCODE -ne 0) { throw 'Echec de la creation de l installateur.' }
