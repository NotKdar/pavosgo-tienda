"""Publica la imagen de autos en TikTok como foto normal."""
import time
from buffer import pedir, canales, crear

url = "https://raw.githubusercontent.com/NotKdar/pavosgo-tienda/6ce296f86530f33cd6db12508cadbc78ff4a2e0d/ejemplo-autos.jpg"
texto = ("🚗 Autos de Fortnite · 9 de diciembre\n\n¿Cuál te llevás? Escribinos por mensaje.\n\n"
         "#fortnite #fortnitenicaragua #tiendafortnite #pavos #nicaragua")
for c in canales():
    if c["service"] == "tiktok":
        numero, error = crear({"channelId": c["id"], "text": texto, "schedulingType": "automatic",
                               "mode": "shareNow", "needsApproval": False, "assets": [{"image": {"url": url}}],
                               "metadata": {"tiktok": {"title": "Autos de Fortnite · 9 de diciembre"}}})
        print("RESULTADO", numero, error)
        for _ in range(12):
            time.sleep(15)
            p = pedir('{ post(input: {id: "%s"}) { status externalLink error { message } } }' % numero)["post"]
            if p["status"] != "sending":
                break
        print("ESTADO", p)
