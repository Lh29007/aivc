# Construit JARVIS.exe (mode dossier) sur Windows.
# Usage : .\scripts\build_windows.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --clean packaging\jarvis.spec

# Configuration externe : le .env est lu à côté de l'exécutable.
Copy-Item .env.example dist\JARVIS\.env.example
if (-not (Test-Path dist\JARVIS\.env)) { Copy-Item .env.example dist\JARVIS\.env }

Write-Host "Build terminé : dist\JARVIS\JARVIS.exe"
Write-Host "Éditer dist\JARVIS\.env (clé OpenRouter ou JARVIS_PROVIDER=llamacpp), puis lancer JARVIS.exe --check"
