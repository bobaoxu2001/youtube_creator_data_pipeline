#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${PROJECT_ROOT}/.venv"
ENV_FILE="${PROJECT_ROOT}/.env"

echo "Setting up local Python environment..."

if [[ ! -d "${VENV_DIR}" ]]; then
  python3 -m venv "${VENV_DIR}"
  echo "Created virtual environment at .venv"
else
  echo "Virtual environment already exists at .venv"
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

python -m pip install --upgrade pip >/dev/null
pip install -r "${PROJECT_ROOT}/requirements.txt"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo
  echo "Missing .env file."
  echo "Create it with:"
  echo "  cp .env.example .env"
  echo "Then edit .env and set:"
  echo "  YOUTUBE_API_KEY=your_real_youtube_data_api_key"
  exit 1
fi

if ! grep -Eq '^[[:space:]]*YOUTUBE_API_KEY[[:space:]]*=[[:space:]]*.+$' "${ENV_FILE}"; then
  echo
  echo "YOUTUBE_API_KEY is missing or empty in .env."
  echo "Edit .env and set:"
  echo "  YOUTUBE_API_KEY=your_real_youtube_data_api_key"
  exit 1
fi

echo
echo "Setup complete."
echo "Next step:"
echo "  make run"
