"""Publica la historia de autos en Facebook si Buffer admite historias."""
from buffer import pedir, canales, crear

tipos = [v["name"] for v in pedir('{ __type(name: "PostTypeFacebook") { enumValues { name } } }')["__type"]["enumValues"]]
print("TIPOS FB", tipos)
url = "https://raw.githubusercontent.com/NotKdar/pavosgo-tienda/6ce296f86530f33cd6db12508cadbc78ff4a2e0d/historia-autos.jpg"
if "story" in tipos:
    for c in canales():
        if c["service"] == "facebook":
            print("RESULTADO", crear({"channelId": c["id"], "schedulingType": "automatic", "mode": "shareNow",
                                       "needsApproval": False, "assets": [{"image": {"url": url}}],
                                       "metadata": {"facebook": {"type": "story"}}}))
