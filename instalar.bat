@echo off
cd /d "%~dp0"
echo == Creador de Videos 3D: instalacion ==
where python >nul 2>nul
if errorlevel 1 (
  echo X Falta Python. Instalalo desde https://www.python.org/downloads/ y marca "Add Python to PATH".
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo . Falta ffmpeg, intento instalarlo...
  winget install -e --id Gyan.FFmpeg
  echo.
  echo IMPORTANTE: cerra esta ventana y volve a abrir instalar.bat para que Windows reconozca ffmpeg.
  pause
  exit /b 0
)
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install chromium
if not exist three.min.js curl -L -o three.min.js https://cdn.jsdelivr.net/npm/three@0.149.0/build/three.min.js
echo.
echo Listo. Para abrir el programa ejecuta iniciar.bat
pause
