#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python3" ]; then
  echo "Environnement absent. Lancement de l'installation..."
  ./INSTALL.command
fi

PORT="${PORT:-8522}"
HOST="${HOST:-127.0.0.1}"
URL="http://${HOST}:${PORT}"

echo "Onoma"
echo "URL: ${URL}"
echo

.venv/bin/python3 -m streamlit run app.py \
  --server.headless true \
  --server.address "${HOST}" \
  --server.port "${PORT}" \
  --browser.gatherUsageStats false
