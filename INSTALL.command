#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 est requis. Installe Python 3.12 ou plus recent, puis relance ce fichier."
  exit 1
fi

python3 - <<'PY'
import sys
if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12 ou plus recent est requis.")
PY

python3 -m venv .venv
source .venv/bin/activate
if [ -d "wheelhouse" ] && find wheelhouse -type f \( -name '*.whl' -o -name '*.tar.gz' \) | grep -q .; then
  python -m pip install --no-index --find-links wheelhouse -r requirements.txt
else
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
fi
python -m pytest

echo
echo "Installation terminee."
echo "Lance ensuite RUN.command."
