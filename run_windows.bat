@echo off
REM Creator: Bouronikos Christos
REM Email: chrisbouronikos@gmail.com
REM Support development: https://paypal.me/christosbouronikos

setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
  if errorlevel 1 (
    echo Existing .venv uses an older Python. Recreating it.
    rmdir /s /q .venv
  )
)

if not exist ".venv" (
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Python 3.11 or newer is required.
    pause
    exit /b 1
  )
)

call .venv\Scripts\activate.bat
python -c "import sys; sys.exit('Python 3.11 or newer is required.') if sys.version_info < (3, 11) else None"
if errorlevel 1 (
  pause
  exit /b 1
)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m papermatrix.main
