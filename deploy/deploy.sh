#!/usr/bin/env bash
# Actualiza el código en la Raspberry Pi y reinicia los servicios.
# Uso desde el PC:  ssh -t daviduser@<ip-pi> ~/projects/mein-planning/deploy/deploy.sh
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> git pull"
git pull --ff-only

echo "==> Instalando dependencias"
venv/bin/python -m pip install -q -r requirements.txt

echo "==> Reiniciando servicios"
sudo systemctl restart mein-planning-api mein-planning-bot

sleep 3
systemctl --no-pager --lines=5 status mein-planning-api mein-planning-bot
echo "==> Salud de la API"
curl -s http://127.0.0.1:8000/api/salud && echo
