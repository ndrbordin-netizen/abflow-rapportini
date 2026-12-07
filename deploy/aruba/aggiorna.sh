#!/usr/bin/env bash
# Aggiorna la demo all'ultima versione del branch e riavvia. Uso: sudo ./deploy/aruba/aggiorna.sh
set -euo pipefail
CARTELLA="$(cd "$(dirname "$0")" && pwd)"
cd "$CARTELLA"
git -C ../.. pull --ff-only
docker compose up -d --build
docker image prune -f >/dev/null
echo "Aggiornato. Stato dei servizi:"
docker compose ps
