"""Publica la tienda de hoy en el feed de Instagram (API oficial de Meta)."""
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent
API = "https://graph.facebook.com"
CUENTA = "pavosgonicaragua"


def pedir(metodo, ruta, token, **kwargs):
    r = requests.request(metodo, f"{API}/{ruta}", timeout=60,
                         headers={"Authorization": f"Bearer {token}"}, **kwargs)
    if not r.ok:
        sys.exit(f"Instagram respondió {r.status_code} en {ruta}: {r.text[:500]}")
    return r.json()


def esperar(contenedor, token):
    for _ in range(30):
        estado = pedir("GET", contenedor, token, params={"fields": "status_code"})
        if estado.get("status_code") == "FINISHED":
            return
        if estado.get("status_code") in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram no aceptó la imagen: {estado}")
        time.sleep(5)
    sys.exit("Instagram tardó demasiado en procesar.")


def buscar_cuenta(token):
    """ID de la cuenta de Instagram enlazada a una página que el permiso puede ver."""
    paginas = pedir("GET", "me/accounts", token,
                    params={"fields": "instagram_business_account{id,username}", "limit": 100})
    for pagina in paginas.get("data", []):
        cuenta = pagina.get("instagram_business_account") or {}
        if cuenta.get("username") == CUENTA:
            return cuenta["id"]
    sys.exit(f"El permiso no ve la cuenta @{CUENTA} en ninguna página. No se publica.")


def main():
    token = os.environ.get("IG_TOKEN", "").strip()
    if not token:
        print("Todavía no hay permiso de Instagram (secreto IG_TOKEN). No se publica.")
        return
    if "--verificar" in sys.argv:
        buscar_cuenta(token)
        print(f"Conexión correcta: el permiso ve @{CUENTA}. No se publicó nada.")
        return
    base = os.environ["BASE_URL"].rstrip("/")  # URL pública del commit actual

    carpeta = RAIZ / "publicaciones" / dt.datetime.now(dt.timezone.utc).date().isoformat()
    imagenes = sorted(carpeta.glob("*.jpg"))
    if not imagenes:
        sys.exit("No hay imágenes de la tienda de hoy.")

    usuario = buscar_cuenta(token)

    registro = carpeta / "publicado.json"
    if registro.exists():
        print("La tienda de hoy ya estaba publicada.")
        return
    texto = (carpeta / "texto.txt").read_text(encoding="utf-8")
    urls = [f"{base}/{i.relative_to(RAIZ).as_posix()}" for i in imagenes]

    def contenedor(**datos):
        nuevo = pedir("POST", f"{usuario}/media", token, data=datos)["id"]
        esperar(nuevo, token)
        return nuevo

    if len(urls) == 1:
        final = contenedor(image_url=urls[0], caption=texto)
    else:
        hijos = [contenedor(image_url=u, is_carousel_item="true") for u in urls]
        final = contenedor(media_type="CAROUSEL", children=",".join(hijos), caption=texto)
    publicada = pedir("POST", f"{usuario}/media_publish", token, data={"creation_id": final})["id"]
    registro.write_text(json.dumps({"id": publicada}, indent=2))
    print("Publicada la tienda con", len(urls), "imágenes.")


if __name__ == "__main__":
    main()
