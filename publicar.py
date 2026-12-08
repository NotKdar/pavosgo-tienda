"""Publica como historias de Instagram las imágenes más recientes (API oficial de Meta)."""
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent
API = "https://graph.instagram.com"
CUENTA = "pavosgonicaragua"


def pedir(metodo, ruta, token, **kwargs):
    r = requests.request(metodo, f"{API}/{ruta}", timeout=60,
                         headers={"Authorization": f"Bearer {token}"}, **kwargs)
    if not r.ok:
        sys.exit(f"Instagram respondió {r.status_code} en {ruta}: {r.text[:500]}")
    return r.json()


def main():
    token = os.environ.get("IG_TOKEN", "").strip()
    if not token:
        print("Todavía no hay permiso de Instagram (secreto IG_TOKEN). No se publica.")
        return
    base = os.environ["BASE_URL"].rstrip("/")  # URL pública del commit actual

    carpeta = RAIZ / "historias" / dt.datetime.now(dt.timezone.utc).date().isoformat()
    imagenes = sorted(carpeta.glob("*.jpg"))
    if not imagenes:
        sys.exit("No hay imágenes de la tienda de hoy.")

    yo = pedir("GET", "me", token, params={"fields": "user_id,username"})
    if yo["username"] != CUENTA:
        sys.exit(f"El permiso es de otra cuenta ({yo['username']}). No se publica.")

    registro = carpeta / "publicado.json"
    hechas = json.loads(registro.read_text()) if registro.exists() else {}
    for imagen in imagenes:
        if imagen.name in hechas:
            print(imagen.name, "ya estaba publicada.")
            continue
        url = f"{base}/{imagen.relative_to(RAIZ).as_posix()}"
        contenedor = pedir("POST", f"{yo['user_id']}/media", token,
                           data={"image_url": url, "media_type": "STORIES"})["id"]
        for _ in range(30):
            estado = pedir("GET", contenedor, token, params={"fields": "status_code"})
            if estado.get("status_code") == "FINISHED":
                break
            if estado.get("status_code") in ("ERROR", "EXPIRED"):
                sys.exit(f"Instagram no aceptó {imagen.name}: {estado}")
            time.sleep(5)
        else:
            sys.exit(f"Instagram tardó demasiado con {imagen.name}.")
        hechas[imagen.name] = pedir("POST", f"{yo['user_id']}/media_publish", token,
                                    data={"creation_id": contenedor})["id"]
        registro.write_text(json.dumps(hechas, indent=2))
        print("Publicada", imagen.name)


if __name__ == "__main__":
    main()
