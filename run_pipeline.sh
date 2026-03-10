#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${PROJECT_ROOT}/.venv"
ENV_FILE="${PROJECT_ROOT}/.env"

if [[ ! -d "${VENV_DIR}" ]]; then
  echo "Virtual environment not found at .venv."
  echo "Run setup first:"
  echo "  ./setup.sh"
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Missing .env file."
  echo "Create it with:"
  echo "  cp .env.example .env"
  echo "Then set YOUTUBE_API_KEY in .env."
  exit 1
fi

if ! grep -Eq '^[[:space:]]*YOUTUBE_API_KEY[[:space:]]*=[[:space:]]*.+$' "${ENV_FILE}"; then
  echo "YOUTUBE_API_KEY is missing or empty in .env."
  echo "Please update .env and try again."
  exit 1
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

echo "Running YouTube creator data pipeline..."
python -m src.pipeline
