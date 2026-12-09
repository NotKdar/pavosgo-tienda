"""Autos con fecha correcta: historia en Facebook y foto en TikTok."""
import time
from buffer import pedir, canales, crear

base = "https://raw.githubusercontent.com/NotKdar/pavosgo-tienda/256e0a6eaf2c0c5ddd0048060753eca3b443360f/"
texto = ("🚗 Autos de Fortnite · 8 de diciembre\n\n¿Cuál te llevás? Escribinos por mensaje.\n\n"
         "#fortnite #fortnitenicaragua #tiendafortnite #pavos #nicaragua")
cuales = []
for c in canales():
    print("Canal:", c["service"], c["name"])
    comun = {"channelId": c["id"], "schedulingType": "automatic", "mode": "shareNow", "needsApproval": False}
    if c["service"] == "facebook":
        e = {**comun, "assets": [{"image": {"url": base + "historia-autos.jpg"}}],
             "metadata": {"facebook": {"type": "story"}}}
    elif c["service"] == "tiktok":
        e = {**comun, "text": texto, "assets": [{"image": {"url": base + "ejemplo-autos.jpg"}}],
             "metadata": {"tiktok": {"title": "Autos de Fortnite · 8 de diciembre"}}}
    else:
        continue
    numero, error = crear(e)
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
