#!/usr/bin/env bash
# Abre el Creador de Videos 3D en el navegador (http://127.0.0.1:5070)
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || ./instalar.sh || exit 1
exec .venv/bin/python app_video.py
