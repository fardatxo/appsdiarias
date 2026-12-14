#!/usr/bin/env bash
# Abre la hoja de cálculo. Sin argumentos: consola interactiva; con un fichero: ejecuta sus órdenes.
#   ./hoja.sh
#   ./hoja.sh ejemplos/presupuesto.txt
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f out/hoja/Main.class ]; then ./compilar.sh > /dev/null; fi
java -cp out hoja.Main "$@"
