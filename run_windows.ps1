# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

# Run with: right-click → "Run with PowerShell"
# Or from a terminal: powershell -ExecutionPolicy Bypass -File run_windows.ps1

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

# Re-launch with execution policy bypass if needed (handles right-click "Run with PowerShell")
if ((Get-ExecutionPolicy -Scope Process) -ne 'Bypass') {
    powershell.exe -ExecutionPolicy Bypass -File $MyInvocation.MyCommand.Path @args
    exit $LASTEXITCODE
}

Write-Host "============================================" -ForegroundColor Cyan
Write-Host " PaperMatrix - Starting up..." -ForegroundColor Cyan
Write-Host "============================================"
Write-Host ""

# ── Step 1: Find a suitable Python (3.11+) ──────────────────────────────────
$PYTHON_BIN = $null

foreach ($candidate in @("py", "python", "python3")) {
    try {
        $found = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($found) {
            $ok = & $candidate -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $PYTHON_BIN = $candidate
                break
            }
        }
    } catch { }
}

if (-not $PYTHON_BIN) {
    Write-Host ""
    Write-Host "[INFO] Python 3.11+ not found. Attempting to install via Windows Package Manager (winget)..." -ForegroundColor Cyan
    Write-Host ""
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements --override "/passive PrependPath=1 Include_test=0"
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "ERROR: Winget installation failed or was cancelled." -ForegroundColor Red
        Write-Host ""
        Write-Host "Please install Python manually from: https://www.python.org/downloads/" -ForegroundColor Yellow
        Write-Host "IMPORTANT: Check 'Add Python to PATH' during installation." -ForegroundColor Yellow
        Write-Host ""
        Read-Host "Press Enter to exit"
        exit 1
    }
    Write-Host ""
    Write-Host "[OK] Python installed successfully." -ForegroundColor Green
    Write-Host ""
    Write-Host "IMPORTANT: You MUST close this window and run the script again" -ForegroundColor Yellow
    Write-Host "to refresh your system PATH and start the app." -ForegroundColor Yellow
    Write-Host ""
    Read-Host "Press Enter to exit"
    exit 0
}

$pyVersion = & $PYTHON_BIN --version
Write-Host "[OK] Found Python: $PYTHON_BIN ($pyVersion)" -ForegroundColor Green

# ── Step 2: Create / validate the virtual environment ───────────────────────
if (Test-Path ".venv\Scripts\python.exe") {
    & ".\.venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[INFO] Existing .venv uses an older Python. Recreating it..." -ForegroundColor Yellow
        Remove-Item -Recurse -Force ".venv"
    }
}

if (-not (Test-Path ".venv")) {
    Write-Host "[INFO] Creating virtual environment..." -ForegroundColor Cyan
    & $PYTHON_BIN -m venv .venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: Failed to create virtual environment." -ForegroundColor Red
        Read-Host "Press Enter to exit"
        exit 1
    }
    Write-Host "[OK] Virtual environment created." -ForegroundColor Green
}

# ── Step 3: Install dependencies (no Activate.ps1 — avoids execution policy issues) ─
$PY = ".\.venv\Scripts\python.exe"

Write-Host "[INFO] Upgrading pip..." -ForegroundColor Cyan
& $PY -m pip install --upgrade pip --quiet

Write-Host "[INFO] Installing / checking requirements..." -ForegroundColor Cyan
& $PY -m pip install -r requirements.txt --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install requirements. Check your internet connection." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "[OK] All dependencies satisfied." -ForegroundColor Green
Write-Host ""

# ── Step 4: Launch PaperMatrix ───────────────────────────────────────────────
Write-Host "[INFO] Launching PaperMatrix..." -ForegroundColor Cyan
& $PY -m papermatrix.main
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "ERROR: PaperMatrix exited with an error. See above for details." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}
