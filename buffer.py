"""Publica la tienda de hoy en TikTok y Facebook por medio de Buffer.

Con --verificar solo lee los canales: no crea ninguna publicación.
"""
import datetime as dt
import json
import os
import sys
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent
# Canales permitidos: (red, nombre en Buffer)
CANALES = {("facebook", "Pavos Go Nicaragua"), ("tiktok", "pavosgonic")}


def pedir(consulta):
    r = requests.post(
        "https://api.buffer.com",
        headers={"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"},
        json={"query": consulta},
        timeout=60,
    )
    datos = r.json()
    if r.status_code != 200 or datos.get("errors"):
        sys.exit(f"Buffer respondió {r.status_code}: {datos.get('errors')}")
    return datos["data"]


def canales():
    for org in pedir("{ account { organizations { id } } }")["account"]["organizations"]:
        yield from pedir(
            '{ channels(input: {organizationId: "%s"}) { id name service isDisconnected } }' % org["id"]
        )["channels"]


def crear(entrada):
    consulta = """mutation($input: CreatePostInput!) {
      createPost(input: $input) {
        ... on PostActionSuccess { post { id } }
        ... on MutationError { message }
      }
    }"""
    r = requests.post(
        "https://api.buffer.com",
        headers={"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"},
        json={"query": consulta, "variables": {"input": entrada}},
        timeout=120,
    ).json()
    respuesta = (r.get("data") or {}).get("createPost") or {}
    if "post" in respuesta:
        return respuesta["post"]["id"], None
    return None, respuesta.get("message") or r.get("errors")


def publicar():
    base = os.environ["BASE_URL"].rstrip("/")
    carpeta = RAIZ / "publicaciones" / dt.datetime.now(dt.timezone.utc).date().isoformat()
    imagenes = sorted(carpeta.glob("*.jpg"))
    if not imagenes:
        sys.exit("No hay imágenes de la tienda de hoy.")
    texto = (carpeta / "texto.txt").read_text(encoding="utf-8")
    registro = carpeta / "buffer.json"
    hechas = json.loads(registro.read_text()) if registro.exists() else {}
    fallos = []
    for canal in canales():
        red = canal["service"]
        if (red, canal["name"].strip()) not in CANALES or red in hechas:
            continue
        entrada = {
            "channelId": canal["id"],
            "text": texto,
            "schedulingType": "automatic",
            "mode": "shareNow",
            "needsApproval": False,
            "assets": [{"image": {"url": f"{base}/{i.relative_to(RAIZ).as_posix()}"}} for i in imagenes],
        }
        if red == "facebook":
            entrada["metadata"] = {"facebook": {"type": "post"}}
        else:
            entrada["metadata"] = {"tiktok": {"title": texto.splitlines()[0]}}
        numero, error = crear(entrada)
        if error:
            fallos.append(f"{red}: {error}")
        else:
            hechas[red] = numero
            registro.write_text(json.dumps(hechas, indent=2))
            print("Enviada a", red, "con", len(imagenes), "imágenes.")
    if fallos:
        sys.exit("Buffer no aceptó: " + " | ".join(fallos))


def main():
    if not os.environ.get("BUFFER_API_KEY", "").strip():
        print("No hay clave de Buffer. No se publica.")
        return
    if "--verificar" in sys.argv:
        for c in canales():
            print("Canal:", c["service"], "|", c["name"], "| desconectado:", c["isDisconnected"])
        return
    publicar()


if __name__ == "__main__":
    main()
