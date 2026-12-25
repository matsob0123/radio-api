#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
mkdir -p ssl
if [ -e ssl/key.pem ] || [ -e ssl/cert.pem ]; then
  echo "Certificate already exists; refusing to overwrite." >&2
  exit 1
fi
openssl req -x509 -newkey rsa:4096 -nodes -days 3650 -sha256 \
  -keyout ssl/key.pem -out ssl/cert.pem \
  -subj '/CN=airable.wifiradiofrontier.com' \
  -addext 'subjectAltName=DNS:airable.wifiradiofrontier.com,DNS:assets.wifiradiofrontier.com'
# Grant the container's configured supplementary group read access, not everyone.
chgrp "$(id -g)" ssl ssl/cert.pem ssl/key.pem
chmod 750 ssl
chmod 640 ssl/cert.pem ssl/key.pem
echo "Certificate created. Set TLS_GID=$(id -g) in .env if using direct Docker TLS."
echo "Keep ssl/key.pem private and use a dedicated group in shared environments."
