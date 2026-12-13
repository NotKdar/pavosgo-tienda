"""Crea la versión 9:16 (1080x1920) de cada imagen del día, para TikTok.

Las originales (1080x1350, formato de Instagram y Facebook) no cambian.
Cada imagen queda en <carpeta>/tiktok/ con el mismo nombre. Siempre se rehace,
para que coincida con las imágenes del día.
Uso: python formato_tiktok.py [carpeta_del_dia ...]   (sin argumentos: todas las carpetas)
"""
import sys
from pathlib import Path

from PIL import Image, ImageFilter

RAIZ = Path(__file__).resolve().parent
ANCHO, ALTO = 1080, 1920


def vertical(origen, destino):
    foto = Image.open(origen).convert("RGB")
    # fondo: la misma imagen llenando todo el marco, difuminada
    k = max(ANCHO / foto.width, ALTO / foto.height)
    fondo = foto.resize((round(foto.width * k), round(foto.height * k)), Image.LANCZOS)
    x, y = (fondo.width - ANCHO) // 2, (fondo.height - ALTO) // 2
    fondo = fondo.crop((x, y, x + ANCHO, y + ALTO)).filter(ImageFilter.GaussianBlur(22))
    # primer plano: la imagen completa a su ancho original
    centro = foto.resize((ANCHO, round(foto.height * ANCHO / foto.width)), Image.LANCZOS)
    fondo.paste(centro, (0, (ALTO - centro.height) // 2))
    destino.parent.mkdir(parents=True, exist_ok=True)
    fondo.save(destino, quality=95)


def procesar(dia):
    total = 0
    for sub in (".", "autos", "gestos"):
        carpeta = dia / sub
        for origen in sorted(carpeta.glob("*.jpg")):
            vertical(origen, carpeta / "tiktok" / origen.name)
            total += 1
    return total


if __name__ == "__main__":
    dias = [Path(a) for a in sys.argv[1:]] or sorted((RAIZ / "publicaciones").iterdir())
    for dia in dias:
        if dia.is_dir():
            print(f"{dia.name}: {procesar(dia)} imágenes para TikTok")
