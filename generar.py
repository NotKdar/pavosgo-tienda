"""Genera las historias "Tienda de hoy" de Pavos Go Nicaragua (1080x1920, JPG)."""
import datetime as dt
import io
import json
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageChops, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent
API = "https://fortnite-api.com/v2/shop?language=es-419"
ZONA = ZoneInfo("America/Managua")
UTC = dt.timezone.utc

HISTORIAS = 2
POR_HISTORIA = 4

BLANCO = (255, 255, 255)
MORADO = (169, 38, 184)
FONDO = (26, 26, 26)
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
# (x, y, ancho, alto) de cada tarjeta, igual que en el diseño del canvas
TARJETAS = [(31, 578, 464, 462), (552, 700, 464, 481),
            (31, 1100, 464, 494), (552, 1282, 464, 503)]
BARRA = 112


def fecha(texto):
    return dt.datetime.fromisoformat(texto.replace("Z", "+00:00"))


def descargar_tienda():
    """Espera a que la API ya tenga la tienda del día (cambia a las 00:00 UTC)."""
    for _ in range(15):
        r = requests.get(API, timeout=60)
        r.raise_for_status()
        datos = r.json()["data"]
        if fecha(datos["date"]).date() == dt.datetime.now(UTC).date():
            return datos
        print("La API todavía muestra la tienda anterior; reintento en 2 minutos.")
        time.sleep(120)
    sys.exit("La API no actualizó la tienda. No se genera nada.")


def url_imagen(item, oferta):
    imagenes = item.get("images") or {}
    renders = (oferta.get("newDisplayAsset") or {}).get("renderImages") or []
    return (imagenes.get("featured") or (renders[0]["image"] if renders else None)
            or imagenes.get("icon"))


def elegir_skins(datos):
    """Junta precio suelto y precio de lote por skin, y las ordena.

    Orden: primero las que entraron hoy, después las que tienen lote,
    y dentro de cada grupo el orden en que aparecen en la tienda.
    """
    skins = {}
    for oferta in datos["entries"]:
        es_lote = bool(oferta.get("bundle"))
        for item in oferta.get("brItems") or []:
            if (item.get("type") or {}).get("value") != "outfit":
                continue
            s = skins.setdefault(item["id"], {
                "nombre": item["name"], "suelto": None, "lote": None,
                "sale": None, "entra": None, "orden": 10**6, "imagen": None})
            clave = "lote" if es_lote else "suelto"
            precio = oferta["finalPrice"]
            if s[clave] is None or precio < s[clave]:
                s[clave] = precio
            # La fecha de salida del precio suelto manda sobre la del lote
            if not es_lote or s["sale"] is None:
                s["sale"] = fecha(oferta["outDate"])
            entra = fecha(oferta["inDate"])
            s["entra"] = max(entra, s["entra"] or entra)
            layout = oferta.get("layout") or {}
            s["orden"] = min(s["orden"], layout.get("index", 10**6))
            s["imagen"] = s["imagen"] or url_imagen(item, oferta)

    hoy = fecha(datos["date"]).date()
    lista = sorted(
        (s for s in skins.values() if s["imagen"]),
        key=lambda s: (s["entra"].date() != hoy, s["lote"] is None, s["orden"], s["nombre"]))
    vistos, unicas = set(), []
    for s in lista:
        if s["nombre"] not in vistos:
            vistos.add(s["nombre"])
            unicas.append(s)
    return unicas[: HISTORIAS * POR_HISTORIA]


def bebas(tam):
    return ImageFont.truetype(str(RAIZ / "fuentes" / "BebasNeue-Regular.ttf"), tam)


def inter(tam, peso):
    f = ImageFont.truetype(str(RAIZ / "fuentes" / "Inter.ttf"), tam)
    f.set_variation_by_name(peso)
    return f


def miles(n):
    return f"{n:,}".replace(",", ".")


def capa(base, dibujar):
    c = Image.new("RGBA", base.size, (0, 0, 0, 0))
    dibujar(ImageDraw.Draw(c))
    base.alpha_composite(c)


def fondo():
    img = Image.new("RGBA", (1080, 1920), FONDO + (255,))
    capa(img, lambda d: d.ellipse((380, 380, 1560, 1560), fill=(42, 18, 51, 255)))
    capa(img, lambda d: d.ellipse((-300, 1250, 600, 2150), outline=MORADO + (102,), width=4))

    franja = Image.new("RGBA", (1400, 210), (34, 34, 34, 255))
    franja = franja.rotate(12, expand=True, resample=Image.BICUBIC)
    grande = Image.new("RGBA", img.size, (0, 0, 0, 0))
    grande.paste(franja, (600 - franja.width // 2, 575 - franja.height // 2))
    img.alpha_composite(grande)

    def puntos(d):
        for x in range(576, 1080, 32):
            for y in range(16, 440, 32):
                d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=BLANCO + (31,))
    capa(img, puntos)

    # "PAVOS GO" fantasma: solo el contorno
    fuente = bebas(330)
    contorno = Image.new("L", img.size, 0)
    relleno = Image.new("L", img.size, 0)
    ImageDraw.Draw(contorno).text((30, 1730), "PAVOS GO", font=fuente, fill=255,
                                  stroke_width=3, stroke_fill=255)
    ImageDraw.Draw(relleno).text((30, 1730), "PAVOS GO", font=fuente, fill=255)
    borde = ImageChops.subtract(contorno, relleno).point(lambda v: v * 26 // 255)
    fantasma = Image.new("RGBA", img.size, BLANCO + (0,))
    fantasma.putalpha(borde)
    img.alpha_composite(fantasma)
    return img


def recortar(imagen, ancho, alto):
    """Quita el margen transparente y encuadra al personaje desde la cabeza."""
    imagen = imagen.convert("RGBA")
    caja = imagen.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    if caja:
        imagen = imagen.crop(caja)
    cubrir = max(ancho / imagen.width, alto / imagen.height)
    # Mostrar al menos el 70 % de arriba del personaje
    escala = min(cubrir, alto / (imagen.height * 0.70))
    imagen = imagen.resize((max(1, round(imagen.width * escala)),
                            max(1, round(imagen.height * escala))), Image.LANCZOS)
    lienzo = Image.new("RGBA", (ancho, alto), (38, 38, 38, 255))
    capa_img = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    # Centrar por donde está el cuerpo, no por el borde de la imagen
    columnas = list(imagen.getchannel("A").resize((imagen.width, 1), Image.BOX).getdata())
    centro = sum(x * v for x, v in enumerate(columnas)) / (sum(columnas) or 1)
    capa_img.paste(imagen, (round(ancho / 2 - centro), max(0, (alto - imagen.height) // 2)))
    lienzo.alpha_composite(capa_img)
    return lienzo


def tarjeta(img, caja, skin, foto):
    x, y, ancho, alto = caja
    img.paste(recortar(foto, ancho, alto - BARRA), (x, y))
    d = ImageDraw.Draw(img)
    arriba = y + alto - BARRA
    d.rectangle((x, arriba, x + ancho - 1, y + alto - 1), fill=MORADO)

    precio = skin["suelto"] or skin["lote"]
    texto_precio = f"{miles(precio)} pavos"
    tam = 28
    libre = ancho - 40 - 16
    while tam > 18 and d.textlength(skin["nombre"], font=inter(tam, "Bold")) \
            + d.textlength(texto_precio, font=inter(tam, "Bold")) > libre:
        tam -= 1
    fuente = inter(tam, "Bold")
    nombre = skin["nombre"]
    while len(nombre) > 4 and d.textlength(nombre, font=fuente) \
            + d.textlength(texto_precio, font=fuente) > libre:
        nombre = nombre.rstrip("…")[:-1].rstrip() + "…"
    d.text((x + 20, arriba + 42), nombre, font=fuente, fill=BLANCO, anchor="lm")
    d.text((x + ancho - 20, arriba + 42), texto_precio, font=fuente, fill=BLANCO, anchor="rm")

    salida = skin["sale"].astimezone(ZONA)
    sale = f"Sale el {salida.day} {MESES[salida.month - 1][:3]}"
    if skin["suelto"] is None:
        detalle = f"Solo en lote · {sale}"
    elif skin["lote"] is not None:
        detalle = f"Lote: {miles(skin['lote'])} pavos · {sale}"
    else:
        detalle = sale
    d.text((x + 20, arriba + 80), detalle, font=inter(22, "Medium"), fill=BLANCO, anchor="lm")


def historia(dia, grupo):
    """grupo: lista de (skin, foto)."""
    img = fondo()
    d = ImageDraw.Draw(img)
    d.text((64, 78), "TIENDA", font=bebas(150), fill=BLANCO)
    d.text((64, 231), "DE HOY", font=bebas(150), fill=MORADO)
    d.text((552, 223), f"{dia.day} DE {MESES[dia.month - 1].upper()}", font=bebas(84), fill=BLANCO)
    d.text((1016, 600), "@pavosgonicaragua", font=inter(24, "Regular"), fill=BLANCO, anchor="ra")
    for caja, (skin, foto) in zip(TARJETAS, grupo):
        tarjeta(img, caja, skin, foto)
    return img.convert("RGB")


def descargar_foto(url):
    if not url.startswith("https://fortnite-api.com/"):
        raise ValueError(f"Origen de imagen no esperado: {url}")
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return Image.open(io.BytesIO(r.content))


def main():
    datos = descargar_tienda()
    dia = fecha(datos["date"]).date()
    listas = []
    for skin in elegir_skins(datos):
        try:
            listas.append((skin, descargar_foto(skin["imagen"])))
        except Exception as error:
            print(f"Sin imagen para {skin['nombre']}: {error}")
    if not listas:
        sys.exit("No hay skins con imagen. No se genera nada.")

    carpeta = RAIZ / "historias" / dia.isoformat()
    carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta.glob("*.jpg"):
        viejo.unlink()
    for i in range(0, len(listas), POR_HISTORIA):
        ruta = carpeta / f"{i // POR_HISTORIA + 1}.jpg"
        historia(dia, listas[i:i + POR_HISTORIA]).save(ruta, quality=92)
        print("Creada", ruta.relative_to(RAIZ))
    resumen = [{**s, "sale": s["sale"].isoformat(), "entra": s["entra"].isoformat()}
               for s, _ in listas]
    (carpeta / "datos.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
