"""Ejemplo para revisar: solo genera la imagen de autos, no publica."""
from collections import Counter

import generar as g

datos = g.descargar_tienda()
print("TIPOS", Counter((a.get("type") or {}).get("value") for o in datos["entries"] for a in o.get("cars") or []))
autos = g.elegir_autos(datos)
print("AUTOS", [(a["nombre"], a["precio"]) for a in autos])
fotos = {a["imagen"]: g.descargar_foto(a["imagen"]) for a in autos}
if autos:
    g.pagina_autos(g.fecha(datos["date"]).date(), autos, fotos).save("ejemplo-autos.jpg", quality=92)
