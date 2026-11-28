#!/usr/bin/env python3
"""
html_to_video.py — Convierte un archivo HTML en un video MP4.
Uso:
    python3 html_to_video.py archivo.html
    python3 html_to_video.py archivo.html --duracion 10 --fps 30 --ancho 1280 --alto 720
    python3 html_to_video.py archivo.html --salida mi_video.mp4
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path
import tempfile
import os

def instalar_playwright():
    """Instala el browser de Playwright si no está."""
    print("Instalando Chromium para Playwright...")
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)

def html_a_video(
    html_path: str,
    salida: str = None,
    duracion: float = 5.0,
    fps: int = 30,
    ancho: int = 1280,
    alto: int = 720,
    audio: str = None,
    escala: float = 1.0,
):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("ERROR: Playwright no instalado. Corré: pip install playwright --break-system-packages")
        sys.exit(1)

    html_path = Path(html_path).resolve()
    if not html_path.exists():
        print(f"ERROR: No se encontró el archivo: {html_path}")
        sys.exit(1)

    if salida is None:
        salida = html_path.with_suffix(".mp4").name

    salida = Path(salida).resolve()
    total_frames = int(duracion * fps)
    intervalo = 1.0 / fps  # segundos entre frames

    print(f"HTML:      {html_path}")
    print(f"Salida:    {salida}")
    print(f"Tamaño:    {ancho}x{alto}")
    print(f"Duración:  {duracion}s @ {fps}fps = {total_frames} frames")
    print()

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "-",
    ]
    if audio:
        cmd += ["-i", str(Path(audio).resolve())]
    cmd += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
        "-pix_fmt", "yuv420p",
        "-vf", f"scale={ancho - ancho % 2}:{alto - alto % 2}:flags=lanczos+accurate_rnd+full_chroma_int:out_color_matrix=bt709",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    ]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-movflags", "+faststart", str(salida)]

    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    T0 = 1_000_000  # reloj falso (ms)
    t_inicio = time.time()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=[
            "--force-color-profile=srgb",
            "--font-render-hinting=none",
            "--disable-lcd-text",
            "--hide-scrollbars",
            "--use-gl=angle", "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
        ])
        page = browser.new_page(
            viewport={"width": ancho, "height": alto},
            device_scale_factor=escala,
        )

        # Reloj controlado: Date, setTimeout, requestAnimationFrame, performance.now
        page.on("console", lambda m: print("JS:", m.text))
        page.on("pageerror", lambda e: print("JS ERROR:", e))
        page.clock.install(time=T0)
        page.clock.pause_at(T0 + 2)  # segundos; se pausa ANTES de cargar para empezar en 0
        page.goto(html_path.as_uri(), wait_until="networkidle")
        page.evaluate("document.fonts.ready")

        print(f"Capturando {total_frames} frames...")
        t_prev = 0
        for i in range(total_frames):
            t_ms = round(i * 1000 / fps)
            if t_ms > t_prev:
                page.clock.run_for(t_ms - t_prev)
            t_prev = t_ms

            # Animaciones CSS / Web Animations: fijarlas en el instante exacto
            page.evaluate(
                "t => document.getAnimations().forEach(a => { a.pause(); a.currentTime = t; })",
                t_ms,
            )

            ff.stdin.write(page.screenshot(type="png", timeout=120000))

            if (i + 1) % fps == 0 or i == total_frames - 1:
                pct = (i + 1) / total_frames * 100
                print(f"  Frame {i+1:4d}/{total_frames} ({pct:.0f}%) — {time.time()-t_inicio:.1f}s")

        browser.close()

    ff.stdin.close()
    ff.wait()
    if ff.returncode != 0:
        print("ERROR de FFmpeg")
        sys.exit(1)

    size_mb = salida.stat().st_size / 1024 / 1024
    print(f"\n✓ Video generado: {salida} ({size_mb:.1f} MB)")


def main():
    parser = argparse.ArgumentParser(description="Convierte HTML a video MP4.")
    parser.add_argument("html", nargs="?", help="Ruta al archivo HTML")
    parser.add_argument("--salida", "-o", help="Archivo de salida (default: mismo nombre que el HTML)")
    parser.add_argument("--duracion", "-d", type=float, default=5.0, help="Duración en segundos (default: 5)")
    parser.add_argument("--fps", type=int, default=30, help="Frames por segundo (default: 30)")
    parser.add_argument("--ancho", type=int, default=1280, help="Ancho en píxeles (default: 1280)")
    parser.add_argument("--alto", type=int, default=720, help="Alto en píxeles (default: 720)")
    parser.add_argument("--instalar", action="store_true", help="Instalar el browser de Playwright")

    parser.add_argument("--audio", "-a", help="Audio (mp3/wav) para mezclar en el video")
    parser.add_argument("--escala", type=float, default=1.0, help="Escala de píxeles (2 = nítido tipo retina)")

    args = parser.parse_args()

    if args.instalar:
        instalar_playwright()
        if not args.html:
            return

    if not args.html:
        parser.error("se requiere el archivo html")

    html_a_video(
        html_path=args.html,
        salida=args.salida,
        duracion=args.duracion,
        fps=args.fps,
        ancho=args.ancho,
        alto=args.alto,
        audio=args.audio,
        escala=args.escala,
    )


if __name__ == "__main__":
    main()
