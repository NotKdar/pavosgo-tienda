"""Guarda solo los últimos 30 días de publicaciones en el repositorio.

Lo más viejo se borra de la carpeta de trabajo. El historial de git sigue teniéndolo.
Uso: python limpieza.py
"""
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DIAS = 30

if __name__ == "__main__":
    carpetas = sorted(p for p in (RAIZ / "publicaciones").iterdir() if p.is_dir())
    for vieja in carpetas[:-DIAS]:
        shutil.rmtree(vieja)
        print("Borrada", vieja.name)
