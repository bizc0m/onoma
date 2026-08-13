#!/usr/bin/env bash
set -euo pipefail
if [ -x ".venv/bin/python3" ]; then
  .venv/bin/python3 -m streamlit run app.py
else
  python3 -m streamlit run app.py
fi
