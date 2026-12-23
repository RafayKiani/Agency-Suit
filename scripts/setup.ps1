Set-Location (Join-Path $PSScriptRoot "..")
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install --only-binary=:all: -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python main.py doctor
Write-Host "Done. Next: .venv\Scripts\Activate.ps1; python main.py serve"
