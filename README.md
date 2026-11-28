# 🎬 Creador de Videos 3D

Programa local para crear videos MP4 animados (2D y 3D) a partir de código HTML.
Elegís una forma o pegás un código, ves la vista previa y lo grabás a video.
Todo corre en tu computadora: no se sube nada a internet.

## Requisitos
- Python 3.9 o más nuevo
- Internet solo para instalar (unos 200 MB)
- ffmpeg (el instalador intenta instalarlo solo)

## Instalación

**Linux / macOS**
```bash
./instalar.sh
./iniciar.sh
```

**Windows**
Doble clic en `instalar.bat` y después en `iniciar.bat`.
Si el instalador instala ffmpeg, cerralo y volvé a abrirlo cuando termine.

El programa se abre solo en el navegador: http://127.0.0.1:5070
Mientras lo uses, no cierres la ventana negra (terminal).

## Cómo se usa
1. **Rápido:** cambiá título, colores y forma, elegí el formato (reels, horizontal, cuadrado) y apretá **Generar video**.
2. **Con tu propia idea:** abrí el panel **🤖 ¿No tenés código? Pedíselo a una IA**, escribí qué querés ver y apretá **Copiar prompt**.
   Pegalo en ChatGPT, Claude o Gemini, copiá el HTML que te devuelva y pegalo en el cuadro **Pegar código HTML**.
3. Apretá **Generar video**. Tarda varios minutos (se graba cuadro por cuadro). No uses la compu para otras cosas mientras tanto.
4. Los videos quedan en la carpeta `trabajos/`.

## Problemas comunes
- **No abre / falta algo:** corré `./instalar.sh` (o `instalar.bat`) de nuevo.
- **El video sale negro:** pedile a la IA que cumpla las reglas del prompt (usar el tiempo de `requestAnimationFrame`).
- **Tarda mucho:** usá 720p o menos fps, y cerrá otras pestañas.
- **Falla el navegador en Linux:** `sudo .venv/bin/python -m playwright install-deps chromium`

## Licencia
Ver `LICENSE.txt`.

## Descargar

[Descargar ZIP](https://github.com/23jesusalfaro-spec/creador-videos/archive/refs/heads/master.zip)
