"""Imagen de autos con la fecha de Nicaragua (y versión historia). No publica."""
import datetime as dt
from PIL import Image
import generar as g

datos = g.descargar_tienda()
autos = g.elegir_autos(datos)
fotos = {a["imagen"]: g.descargar_foto(a["imagen"]) for a in autos}
img = g.pagina_autos(dt.datetime.now(g.ZONA).date(), autos, fotos)
img.save("ejemplo-autos.jpg", quality=92)
h = Image.new("RGB", (1080, 1920), (26, 26, 26))
h.paste(img, (0, 285))
h.save("historia-autos.jpg", quality=92)
