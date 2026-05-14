@echo off
REM Creator: Bouronikos Christos
REM Email: chrisbouronikos@gmail.com
REM Support development: https://paypal.me/christosbouronikos

setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================
echo  PaperMatrix - Starting up...
echo ============================================
echo.

REM ── Step 1: Find a suitable Python (3.11+) ──────────────────────────────────
set PYTHON_BIN=

REM Try the Windows Python Launcher first (py), then python, then python3
for %%C in (py python python3) do (
    if not defined PYTHON_BIN (
        where %%C >nul 2>&1
        if not errorlevel 1 (
            REM Check version is 3.11+
            %%C -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
            if not errorlevel 1 (
                set PYTHON_BIN=%%C
            )
        )
    )
)

if not defined PYTHON_BIN (
    echo [INFO] Python 3.11+ not found. Attempting to install via Windows Package Manager (winget)...
    echo.
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements --override "/passive PrependPath=1 Include_test=0"
    if errorlevel 1 (
        echo.
        echo ERROR: Winget installation failed or was cancelled.
        echo Please install Python manually from: https://www.python.org/downloads/
        echo IMPORTANT: Check "Add Python to PATH" during installation.
        echo.
        pause
        exit /b 1
    )
    echo.
    echo [OK] Python installed successfully. 
    echo.
    echo IMPORTANT: You MUST close this window and run %~nx0 again 
    echo to refresh your system PATH and start the app.
    echo.
    pause
    exit /b 0
)

echo [OK] Found Python: %PYTHON_BIN%
%PYTHON_BIN% --version

REM ── Step 2: Create / validate the virtual environment ───────────────────────
if exist ".venv\Scripts\python.exe" (
    .venv\Scripts\python.exe -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
    if errorlevel 1 (
        echo [INFO] Existing .venv uses an older Python. Recreating it...
        rmdir /s /q .venv
    )
)

if not exist ".venv" (
    echo [INFO] Creating virtual environment...
    %PYTHON_BIN% -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo [OK] Virtual environment created.
)

REM ── Step 3: Activate and install dependencies ────────────────────────────────
call .venv\Scripts\activate.bat
if errorlevel 1 (
    echo ERROR: Could not activate virtual environment.
    pause
    exit /b 1
)

echo [INFO] Upgrading pip...
python -m pip install --upgrade pip --quiet

echo [INFO] Installing / checking requirements...
python -m pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo ERROR: Failed to install requirements. Check your internet connection.
    pause
    exit /b 1
)

echo [OK] All dependencies satisfied.
echo.

REM ── Step 4: Launch PaperMatrix ───────────────────────────────────────────────
echo [INFO] Launching PaperMatrix...
python -m papermatrix.main
if errorlevel 1 (
    echo.
    echo ERROR: PaperMatrix exited with an error. See above for details.
    pause
    exit /b 1
)
