#!/usr/bin/env bash
# Arranca la aplicación en http://localhost:8000 (o en el puerto que indiques)
cd "$(dirname "$0")" || exit 1
puerto="${1:-8000}"
echo "Abre http://localhost:$puerto (Ctrl+C para parar)"
exec php -S "localhost:$puerto" -t public public/index.php
