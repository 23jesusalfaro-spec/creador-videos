#!/usr/bin/env bash
# Instalador para Linux y macOS. Se corre una sola vez: ./instalar.sh
set -e
cd "$(dirname "$0")"
echo "== Creador de Videos 3D: instalación =="

command -v python3 >/dev/null || { echo "✗ Falta Python 3. En Ubuntu/Debian: sudo apt install python3 python3-venv python3-pip"; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info>=(3,9) else 1)' || { echo "✗ Se necesita Python 3.9 o más nuevo"; exit 1; }

if ! command -v ffmpeg >/dev/null; then
  echo "• Falta ffmpeg, intento instalarlo..."
  if command -v apt >/dev/null; then sudo apt update && sudo apt install -y ffmpeg
  elif command -v brew >/dev/null; then brew install ffmpeg
  else echo "✗ Instalá ffmpeg a mano (https://ffmpeg.org/download.html) y volvé a correr ./instalar.sh"; exit 1; fi
fi

python3 -m venv .venv || { echo "✗ Falta el módulo venv. En Ubuntu/Debian: sudo apt install python3-venv"; exit 1; }
. .venv/bin/activate
python -m pip install --upgrade pip -q
pip install -r requirements.txt

echo "• Descargando el navegador de render (Chromium, ~150 MB)..."
python -m playwright install chromium || { echo "✗ No se pudo descargar Chromium. Revisá tu conexión y volvé a correr ./instalar.sh"; exit 1; }
if [ "$(uname)" = "Linux" ]; then
  echo "• Instalando librerías del sistema para Chromium (puede pedir tu contraseña)..."
  sudo "$VIRTUAL_ENV/bin/python" -m playwright install-deps chromium || echo "  (si al generar un video falla el navegador, corré: sudo .venv/bin/python -m playwright install-deps chromium)"
fi

[ -f three.min.js ] || curl -L -o three.min.js https://cdn.jsdelivr.net/npm/three@0.149.0/build/three.min.js

echo ""
echo "✓ Listo. Para abrir el programa ejecutá:  ./iniciar.sh"
