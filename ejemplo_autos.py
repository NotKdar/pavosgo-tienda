"""Ejemplo para revisar: solo genera la imagen de autos, no publica."""
import generar as g

datos = g.descargar_tienda()
autos = g.elegir_autos(datos)
print("AUTOS", [(a["nombre"], a["precio"]) for a in autos])
fotos = {a["imagen"]: g.descargar_foto(a["imagen"]) for a in autos}
g.pagina_autos(g.fecha(datos["date"]).date(), autos, fotos).save("ejemplo-autos.jpg", quality=92)
