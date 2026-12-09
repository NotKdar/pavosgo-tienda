"""Vuelve a publicar la tienda de hoy con la fecha de Nicaragua."""
import time
from buffer import pedir, canales, crear

base = "https://raw.githubusercontent.com/NotKdar/pavosgo-tienda/e80982591e40fc9d35019037100905242e726f3d/publicaciones/2026-12-09/"
texto = open("texto-hoy.txt", encoding="utf-8").read()
cuales = []
for c in canales():
    print("Canal:", c["service"], c["name"], c["isDisconnected"])
    if c["service"] not in ("facebook", "tiktok", "instagram") or c["isDisconnected"]:
        continue
    entrada = {"channelId": c["id"], "text": texto, "schedulingType": "automatic", "mode": "shareNow",
               "needsApproval": False, "assets": [{"image": {"url": base + n}} for n in ("1.jpg", "2.jpg")]}
    if c["service"] == "facebook":
        entrada["metadata"] = {"facebook": {"type": "post"}}
    elif c["service"] == "tiktok":
        entrada["metadata"] = {"tiktok": {"title": texto.splitlines()[0]}}
    else:
        entrada["metadata"] = {"instagram": {"type": "post", "shouldShareToFeed": True}}
    numero, error = crear(entrada)
    print("RESULTADO", c["service"], numero, error)
    if numero:
        cuales.append((c["service"], numero))
for _ in range(16):
    time.sleep(15)
    estados = [(r, pedir('{ post(input: {id: "%s"}) { status externalLink error { message } } }' % n)["post"]) for r, n in cuales]
    if all(e["status"] != "sending" for _, e in estados):
        break
for r, e in estados:
    print("ESTADO", r, e)
