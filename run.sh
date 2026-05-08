#!/usr/bin/env bash
# Creator: Bouronikos Christos
# Email: chrisbouronikos@gmail.com
# Support development: https://paypal.me/christosbouronikos

set -e

cd "$(dirname "$0")"

if [ -z "${PYTHON_BIN:-}" ]; then
  for candidate in python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      PYTHON_BIN="$candidate"
      break
    fi
  done
fi

if [ -z "${PYTHON_BIN:-}" ]; then
  echo "[INFO] Python 3.11+ not found. Attempting to install via Homebrew..."
  if command -v brew >/dev/null 2>&1; then
    brew install python@3.12
    PYTHON_BIN="python3.12"
  else
    echo "ERROR: Python 3.11+ not found and Homebrew is not installed."
    echo "Please install Python from https://www.python.org/downloads/"
    exit 1
  fi
fi

"${PYTHON_BIN:-python3}" -c 'import sys; sys.exit("Python 3.11 or newer is required.") if sys.version_info < (3, 11) else None'

if [ -x ".venv/bin/python" ]; then
  if ! .venv/bin/python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
    echo "Existing .venv uses an older Python. Recreating it with $PYTHON_BIN."
    rm -rf .venv
  fi
fi

if [ ! -d ".venv" ]; then
  "$PYTHON_BIN" -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m papermatrix.main
