#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
mkdir -p ssl
if [ ! -f .env ]; then
  token=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
  sed -e "s/^ADMIN_TOKEN=$/ADMIN_TOKEN=$token/" -e "s/^TLS_GID=0$/TLS_GID=$(id -g)/" .env.example > .env
  echo "Generated .env with a unique admin token."
fi
case "${1:-docker}" in
  docker)
    docker compose up -d --build
    ;;
  tls)
    test -f ssl/cert.pem && test -f ssl/key.pem || { echo "Run examples/generate-cert.sh first." >&2; exit 1; }
    docker compose -f compose.yml -f compose.tls.yml up -d --build
    ;;
  local)
    set -a
    . ./.env
    set +a
    exec python3 radio_api/server.py --port "${HTTP_PORT:-8080}" --data data
    ;;
  *) echo "Usage: ./setup.sh [docker|tls|local]"; exit 2 ;;
esac
echo "Admin UI: http://YOUR_SERVER:$(sed -n 's/^HTTP_PORT=//p' .env | head -n1)/gui/"
echo "Read ADMIN_TOKEN from .env. Keep it private."
