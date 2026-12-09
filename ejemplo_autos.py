"""Ejemplo para revisar: solo genera la imagen de autos, no publica."""
import json

import generar as g

datos = g.descargar_tienda()
for o in datos["entries"]:
    if any((a.get("type") or {}).get("value") == "body" for a in o.get("cars") or []):
        print("OFERTA", json.dumps({"cars": [{"name": a["name"], "images": a.get("images")} for a in o["cars"]],
                                    "nda": o.get("newDisplayAsset"), "bundle": o.get("bundle")})[:2500])
