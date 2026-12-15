#!/usr/bin/env bash
# Abre la hoja de cálculo. Sin argumentos: consola interactiva.
#   ./hoja.sh
#   ./hoja.sh ejemplos/presupuesto.txt   ejecuta un fichero de órdenes
#   ./hoja.sh cuentas.hoja               abre una hoja guardada
set -euo pipefail
raiz="$(cd "$(dirname "$0")" && pwd)" # sin cambiar de carpeta: las rutas son relativas a donde estés
# Compila la primera vez y cuando haya cambiado algún fuente
if [ ! -f "$raiz/out/hoja/Main.class" ] || [ -n "$(find "$raiz/src" -name '*.java' -newer "$raiz/out/hoja/Main.class")" ]; then
  "$raiz/compilar.sh" > /dev/null
fi
java -cp "$raiz/out" hoja.Main "$@"
