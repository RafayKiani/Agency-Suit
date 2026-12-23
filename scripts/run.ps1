Set-Location (Join-Path $PSScriptRoot "..")
if (Test-Path .venv) { .venv\Scripts\Activate.ps1 }
python main.py @args
