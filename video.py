"""Arma el video de TikTok del día: todas las imágenes publicadas, 6 s cada una, con audio lofi.

Sale en 1080x1920 (9:16). El audio se genera aquí mismo (no es música con licencia).
Uso: python video.py  (crea publicaciones/<día UTC>/video.mp4)
"""
import datetime as dt
import hashlib
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent
SEGUNDOS = 6  # por imagen
SR = 44100
BPM = 76
ACORDES = [[220.0, 261.6, 329.6, 392.0], [174.6, 220.0, 261.6, 329.6],
           [130.8, 164.8, 196.0, 220.0], [196.0, 246.9, 329.6, 392.0]]


def _hash(ruta):
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def imagenes(dia):
    """Imágenes del día sin repetir; el cierre ("Síguenos") va siempre al final."""
    cierre = _hash(RAIZ / "marca" / "seguir.jpg") if (RAIZ / "marca" / "seguir.jpg").exists() else None
    orden = sorted(dia.glob("*.jpg")) + sorted((dia / "autos").glob("*.jpg")) + sorted((dia / "gestos").glob("*.jpg"))
    vistos, contenido, hay_cierre = set(), [], False
    for p in orden:
        h = _hash(p)
        if h == cierre:
            hay_cierre = True
        elif h not in vistos:
            vistos.add(h)
            contenido.append(p)
    return contenido + ([RAIZ / "marca" / "seguir.jpg"] if hay_cierre else [])


def audio_lofi(segundos, ruta):
    """Acordes suaves, bajo, bombo leve y un poco de textura de vinilo."""
    n = int(SR * segundos)
    t_total = np.arange(n) / SR
    out = np.zeros(n)
    compas = 4 * 60 / BPM
    rng = np.random.default_rng(7)
    k = 0
    while k * compas < segundos:
        ini = int(k * compas * SR)
        fin = min(n, ini + int(compas * SR))
        tt = np.arange(fin - ini) / SR
        seg = np.zeros(fin - ini)
        for f in ACORDES[k % 4]:
            seg += 0.5 * np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 1.002 * tt)
        out[ini:fin] += seg * np.exp(-tt * 0.9) * 0.16
        k += 1
    for b in range(int(segundos / (60 / BPM)) + 1):
        ini = int(b * 60 / BPM * SR)
        if ini >= n:
            break
        if b % 4 in (0, 2):  # bajo y bombo suave
            fin = min(n, ini + int(0.25 * SR))
            tt = np.arange(fin - ini) / SR
            raiz = ACORDES[(b // 4) % 4][0] / 2
            out[ini:fin] += np.sin(2 * np.pi * raiz * tt) * np.exp(-tt * 5) * 0.3
            f = 60 + 60 * np.exp(-tt * 30)
            out[ini:fin] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 12) * 0.5
        if b % 2 == 1:  # chasquido de hi-hat
            fin = min(n, ini + int(0.05 * SR))
            ruido = rng.standard_normal(fin - ini) * np.exp(-np.arange(fin - ini) / SR * 90)
            out[ini:fin] += ruido * 0.05
    out += rng.standard_normal(n) * 0.004 * (rng.random(n) < 0.02)  # vinilo
    out = np.convolve(out, np.ones(6) / 6, mode="same")  # quita brillo
    out = np.tanh(out * 1.3) * 0.8
    fundido = int(1.5 * SR)
    out[-fundido:] *= np.linspace(1, 0, fundido)
    entrada = int(0.2 * SR)
    out[:entrada] *= np.linspace(0, 1, entrada)
    pcm = (np.clip(out, -1, 1) * 32767).astype("<i2")
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def crear(dia):
    """Escribe dia/video.mp4. Devuelve la ruta, o None si no hay imágenes."""
    fotos = imagenes(dia)
    if not fotos:
        return None
    total = SEGUNDOS * len(fotos)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        audio = tmp / "lofi.wav"
        audio_lofi(total, audio)
        lista = tmp / "lista.txt"
        clips = []
        for i, foto in enumerate(fotos, 1):
            clip = tmp / f"clip{i}.mp4"
            filtro = (
                "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:5[bg];"
                "[0:v]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"
                f"fade=t=in:st=0:d=0.4,fade=t=out:st={SEGUNDOS - 0.4}:d=0.4,format=yuv420p[v]"
            )
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", str(SEGUNDOS),
                            "-i", str(foto), "-filter_complex", filtro, "-map", "[v]", "-r", "30",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(clip)], check=True)
            clips.append(clip)
        lista.write_text("".join(f"file '{c}'\n" for c in clips), encoding="utf-8")
        destino = dia / "video.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                        "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(destino)], check=True)
    print(f"Video: {destino} ({len(fotos)} imágenes, {total} s)")
    return destino


if __name__ == "__main__":
    hoy = dt.datetime.now(dt.timezone.utc).date()
    carpeta = RAIZ / "publicaciones" / hoy.isoformat()
    if not carpeta.exists():
        sys.exit("No hay carpeta de hoy.")
    if crear(carpeta) is None:
        sys.exit("No hay imágenes para el video.")
