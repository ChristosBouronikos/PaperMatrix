# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

if (Test-Path ".venv\Scripts\python.exe") {
    & ".\.venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Existing .venv uses an older Python. Recreating it."
        Remove-Item -Recurse -Force ".venv"
    }
}

if (-not (Test-Path ".venv")) {
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Python 3.11 or newer is required."
        exit 1
    }
}

& ".\.venv\Scripts\Activate.ps1"
python -c "import sys; sys.exit('Python 3.11 or newer is required.') if sys.version_info < (3, 11) else None"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m papermatrix.main
