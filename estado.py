"""Autos y gestos del 8 dic como publicación normal en Instagram, Facebook y TikTok."""
import time

import requests

from buffer import canales, crear, pedir

BASE = "https://raw.githubusercontent.com/NotKdar/pavosgo-tienda/b56c3f38bb5df354b4f86ce47c19059cb5cc4e51/publicaciones/piloto/"
CANALES = {("instagram", "pavosgonicaragua"), ("facebook", "pavos go nicaragua"), ("tiktok", "pavosgonic")}
POSTS = {"autos": ["autos.jpg"], "gestos": ["gestos-1.jpg", "gestos-2.jpg"]}

mios = [c for c in canales() if (c["service"], c["name"].strip().lower()) in CANALES]
print("Canales:", [(c["service"], c["name"]) for c in mios])
enviados = []
for nombre, fotos in POSTS.items():
    r = requests.get(f"{BASE}texto-{nombre}.txt", timeout=60)
    r.raise_for_status()
    texto = r.content.decode("utf-8")
    for c in mios:
        red = c["service"]
        extra = {"instagram": {"type": "post", "shouldShareToFeed": True},
                 "facebook": {"type": "post"},
                 "tiktok": {"title": texto.splitlines()[0]}}[red]
        numero, error = crear({"channelId": c["id"], "text": texto, "schedulingType": "automatic",
                               "mode": "shareNow", "needsApproval": False,
                               "assets": [{"image": {"url": BASE + f}} for f in fotos],
                               "metadata": {red: extra}})
        print("RESULTADO", nombre, red, numero, error)
        if numero:
            enviados.append((nombre, red, numero))

estados = []
for _ in range(20):
    time.sleep(15)
    estados = [(n, r, pedir('{ post(input: {id: "%s"}) { status externalLink error { message } } }' % i)["post"])
               for n, r, i in enviados]
    if all(e["status"] == "sent" or e["status"] == "error" for _, _, e in estados):
        break
for n, r, e in estados:
    print("ESTADO", n, r, e)
