"""Publica en Instagram, Facebook y TikTok por medio de Buffer.

Orden: skins, 5 minutos después autos y 5 minutos después gestos.

Con --verificar solo lee los canales: no crea ninguna publicación.
TikTok: entre semana salen el video del día (video.py, 6:15) y los tres posts de imágenes
9:16 (skins, autos y gestos). Sábado y domingo no sale nada en TikTok (se hace a mano).
En el registro, "tiktok" es el post de imágenes y "tiktok_video" es el video.
"""
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

RAIZ = Path(__file__).resolve().parent
ZONA = ZoneInfo("America/Managua")
# (nombre, subcarpeta del día)
PUBLICACIONES = (("skins", "."), ("autos", "autos"), ("gestos", "gestos"))
SEPARACION = 5 * 60  # segundos entre una publicación y la siguiente
# Canales permitidos: (red, nombre en Buffer)
CANALES = {("instagram", "pavosgonicaragua"), ("facebook", "pavos go nicaragua"), ("tiktok", "pavosgonic")}


def fin_de_semana(ahora=None):
    """Sábado o domingo en Managua (el día en que corre la publicación)."""
    ahora = (ahora or dt.datetime.now(ZONA)).astimezone(ZONA)
    return ahora.weekday() >= 5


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


def publicar(solo_video=False, sin_video=False):
    base = os.environ["BASE_URL"].rstrip("/")
    dia = RAIZ / "publicaciones" / dt.datetime.now(dt.timezone.utc).date().isoformat()
    if not any(dia.glob("*.jpg")):
        sys.exit("No hay imágenes de la tienda de hoy.")
    mios = [c for c in canales() if (c["service"], c["name"].strip().lower()) in CANALES]
    for falta in sorted({red for red, _ in CANALES} - {c["service"] for c in mios}):
        print(f"::warning::No se encontró el canal de {falta} en Buffer.")

    fallos = []
    if solo_video:
        publicar_video(dia, base, mios, fallos)
        if fallos:
            sys.exit("Buffer no aceptó: " + " | ".join(fallos))
        return
    anterior = None  # cuándo salió la publicación anterior en esta corrida
    for nombre, subcarpeta in PUBLICACIONES:
        carpeta = dia / subcarpeta
        imagenes = sorted(carpeta.glob("*.jpg"), key=lambda i: int(i.stem))
        if not imagenes:
            print("Hoy no hay imágenes de", nombre)
            continue
        verticales = sorted((carpeta / "tiktok").glob("*.jpg"), key=lambda i: int(i.stem))
        registro = carpeta / "buffer.json"
        hechas = json.loads(registro.read_text()) if registro.exists() else {}
        if "tiktok" not in hechas and fin_de_semana():
            # Queda registrado para que el día cuente como completo sin TikTok
            hechas["tiktok"] = "omitido"
            registro.write_text(json.dumps(hechas, indent=2))
        pendientes = [c for c in mios if c["service"] not in hechas]
        if not pendientes:
            continue
        if anterior is not None:
            time.sleep(max(0, anterior + SEPARACION - time.monotonic()))
        anterior = time.monotonic()
        texto = (carpeta / "texto.txt").read_text(encoding="utf-8")
        for canal in pendientes:
            red = canal["service"]
            fotos = verticales if red == "tiktok" else imagenes
            if len(fotos) != len(imagenes):
                fallos.append(f"{nombre} en {red}: faltan imágenes ({len(fotos)} de {len(imagenes)})")
                continue
            urls = [f"{base}/{i.relative_to(RAIZ).as_posix()}" for i in fotos]
            extra = {"instagram": {"type": "post", "shouldShareToFeed": True},
                     "facebook": {"type": "post"},
                     "tiktok": {"title": texto.splitlines()[0]}}[red]
            try:
                numero, error = crear({
                    "channelId": canal["id"],
                    "text": texto,
                    "schedulingType": "automatic",
                    "mode": "shareNow",
                    "needsApproval": False,
                    "assets": [{"image": {"url": u}} for u in urls],
                    "metadata": {red: extra},
                })
            except requests.RequestException as problema:
                numero, error = None, problema
            if error:
                fallos.append(f"{nombre} en {red}: {error}")
            else:
                hechas[red] = numero
                registro.write_text(json.dumps(hechas, indent=2))
                print("Enviada", nombre, "a", red, "con", len(fotos), "imágenes.")
    if not sin_video:
        publicar_video(dia, base, mios, fallos)
    if fallos:
        sys.exit("Buffer no aceptó: " + " | ".join(fallos))


def publicar_video(dia, base, mios, fallos):
    """TikTok: el video del día, entre semana. Queda anotado como "tiktok_video" en el registro de skins."""
    registro = dia / "buffer.json"
    estado = json.loads(registro.read_text()) if registro.exists() else {}
    if "tiktok_video" in estado:
        return
    if fin_de_semana():
        estado["tiktok_video"] = "omitido"
        registro.write_text(json.dumps(estado, indent=2))
        return
    canal = [c for c in mios if c["service"] == "tiktok"]
    video = dia / "video.mp4"
    if not canal:
        print("::warning::No se encontró el canal de TikTok en Buffer.")
        return
    if not video.exists():
        print("::warning::No hay video.mp4 de hoy; el video de TikTok no se publica esta corrida.")
        return
    texto = (dia / "texto.txt").read_text(encoding="utf-8")
    url = f"{base}/{video.relative_to(RAIZ).as_posix()}"
    try:
        numero, error = crear({
            "channelId": canal[0]["id"],
            "text": texto,
            "schedulingType": "automatic",
            "mode": "shareNow",
            "needsApproval": False,
            "assets": [{"video": {"url": url}}],
            "metadata": {"tiktok": {"title": texto.splitlines()[0]}},
        })
    except requests.RequestException as problema:
        numero, error = None, problema
    if error:
        fallos.append(f"video en tiktok: {error}")
    else:
        estado["tiktok_video"] = numero
        registro.write_text(json.dumps(estado, indent=2))
        print("Enviado video a tiktok.")


def main():
    if not os.environ.get("BUFFER_API_KEY", "").strip():
        print("No hay clave de Buffer. No se publica.")
        return
    if "--verificar" in sys.argv:
        for c in canales():
            print("Canal:", c["service"], "|", c["name"], "| desconectado:", c["isDisconnected"])
        return
    publicar(solo_video="--solo-video" in sys.argv, sin_video="--sin-video" in sys.argv)


if __name__ == "__main__":
    main()
