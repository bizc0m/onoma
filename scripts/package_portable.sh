#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT_DIR="${ROOT}/outputs"
NAME="onoma-portable-${STAMP}"
BUILD_DIR="${OUT_DIR}/${NAME}"
ZIP_PATH="${OUT_DIR}/${NAME}.zip"
WHEELHOUSE="${ROOT}/wheelhouse"

mkdir -p "${OUT_DIR}"
rm -rf "${BUILD_DIR}" "${WHEELHOUSE}"
mkdir -p "${BUILD_DIR}"

python3 -m pip download -r "${ROOT}/requirements.txt" -d "${WHEELHOUSE}"

rsync -a \
  --exclude '.git/' \
  --exclude '.venv/' \
  --exclude '.pytest_cache/' \
  --exclude '__pycache__/' \
  --exclude '*.pyc' \
  --exclude 'outputs/' \
  --exclude 'work/' \
  "${ROOT}/" "${BUILD_DIR}/"

rm -rf "${WHEELHOUSE}"

find "${BUILD_DIR}" -type d -name '__pycache__' -prune -exec rm -rf {} +
find "${BUILD_DIR}" -type f -name '*.pyc' -delete

chmod +x "${BUILD_DIR}/INSTALL.command" "${BUILD_DIR}/RUN.command" "${BUILD_DIR}/scripts/"*.sh

(
  cd "${OUT_DIR}"
  rm -f "${ZIP_PATH}"
  zip -qr "${ZIP_PATH}" "${NAME}"
)

du -sh "${BUILD_DIR}" "${ZIP_PATH}"
echo "${ZIP_PATH}"
