#!/usr/bin/env bash
set -euo pipefail

if [ ! -f .env ]; then
  echo ".env not found. Copy .env.example to .env first."
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon not reachable. Start Docker Desktop (macOS/Windows) or start the Docker service (Linux), then re-run."
  exit 1
fi

mkdir -p n8n_data data resume
python3 scripts/init_validation.py --path data/sent_log.csv
if ! docker compose up -d; then
  echo "docker compose failed. If you're on Linux and see a permission error, try: sudo docker compose up -d"
  exit 1
fi

echo "n8n is starting on http://localhost:5678"
