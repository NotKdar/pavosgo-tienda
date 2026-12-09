"""Genera el carrusel "Tienda de hoy" de Pavos Go Nicaragua (1080x1350, JPG)."""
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

ANCHO, ALTO = 1080, 1350    # publicación de feed 4:5
COLUMNAS, FILAS = 4, 4
POR_PAGINA = COLUMNAS * FILAS
SEP = 12
MARGEN = 34
ARRIBA, ABAJO = 205, 1275   # zona de la cuadrícula
PIE = 74                    # alto de la barra de texto de cada casilla

BLANCO = (255, 255, 255)
MORADO = (169, 38, 184)
FONDO = (26, 26, 26)
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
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


def render(oferta):
    renders = (oferta.get("newDisplayAsset") or {}).get("renderImages") or []
    return renders[0]["image"] if renders else None


def disfraces(oferta):
    """Skins incluidas en una oferta, sin repetir por nombre."""
    vistos = {}
    for item in oferta.get("brItems") or []:
        if (item.get("type") or {}).get("value") == "outfit":
            vistos.setdefault(item["name"], item)
    return list(vistos.values())


def elegir_casillas(datos):
    """Arma las casillas: skins sueltas y lotes que traen dos o más skins.

    El precio de una skin es la oferta más barata que la trae sola (aunque venga
    con accesorios). Se ordenan por sección de la tienda.
    """
    hoy = fecha(datos["date"]).date()
    skins, lotes = {}, {}
    for oferta in datos["entries"]:
        items = disfraces(oferta)
        if not items:
            continue
        seccion = (oferta.get("layout") or {}).get("index", 10**6)
        # Estreno: skin que apareció en el juego ayer u hoy
        estreno = any(i.get("added") and (hoy - fecha(i["added"]).date()).days <= 1 for i in items)
        base = {"estreno": estreno, "precio": oferta["finalPrice"], "normal": oferta["regularPrice"],
                "sale": fecha(oferta["outDate"]), "entra": fecha(oferta["inDate"]),
                "seccion": seccion}
        if len(items) > 1:
            nombre = (oferta.get("bundle") or {}).get("name") or " + ".join(i["name"] for i in items)
            imagen = (oferta.get("bundle") or {}).get("image") or render(oferta)
            if imagen:
                lotes[nombre] = {**base, "tipo": "lote", "nombre": nombre, "imagen": imagen,
                                 "trae": [i["name"] for i in items]}
            continue
        item = items[0]
        imagenes = item.get("images") or {}
        imagen = imagenes.get("featured") or render(oferta) or imagenes.get("icon")
        if imagen:
            skins.setdefault(item["name"], []).append(
                {**base, "tipo": "skin", "nombre": item["name"], "imagen": imagen})

    casillas = list(lotes.values())
    for ofertas in skins.values():
        ofertas.sort(key=lambda o: o["precio"])
        suelta = dict(ofertas[0])
        mayores = [o["precio"] for o in ofertas[1:] if o["precio"] > suelta["precio"]]
        suelta["con_lote"] = min(mayores) if mayores else None
        casillas.append(suelta)

    # Cada sección sale junta. Primero las que traen estrenos, después las que
    # cambiaron completas hoy;
    # entre ellas, las que venden lote de varias skins (colecciones), después las
    # que tienen lote de una skin, y al final el resto.
    secciones = {}
    for c in casillas:
        secciones.setdefault(c["seccion"], []).append(c)

    def prioridad(numero):
        grupo = secciones[numero]
        parte_de_hoy = sum(c["entra"].date() == hoy for c in grupo) / len(grupo)
        coleccion = any(c["tipo"] == "lote" for c in grupo)
        con_lote = any(c.get("con_lote") for c in grupo)
        sin_estreno = not any(c["estreno"] for c in grupo)
        return (sin_estreno, parte_de_hoy == 0, parte_de_hoy < 1, not coleccion, not con_lote, -parte_de_hoy, numero)
    return [c for numero in sorted(secciones, key=prioridad)
            for c in sorted(secciones[numero], key=lambda c: (c["tipo"] != "lote", c["nombre"]))]


def espacios(casillas):
    return sum(2 if c["tipo"] == "lote" else 1 for c in casillas)


def cuantas_paginas(casillas, hoy):
    """Dos imágenes; una tercera solo si lo que entró hoy no cabe en dos."""
    if espacios(casillas) <= POR_PAGINA:
        return 1
    de_hoy = [c for c in casillas if c["entra"].date() == hoy]
    return 3 if len(acomodar(de_hoy, 2)) < len(de_hoy) else 2


def acomodar(casillas, paginas):
    """Coloca las casillas en la cuadrícula; un lote ocupa dos columnas."""
    ocupado, puestas = set(), []
    for c in casillas:
        ancho = 2 if c["tipo"] == "lote" else 1
        for pag, fila, col in ((p, f, k) for p in range(paginas) for f in range(FILAS)
                               for k in range(COLUMNAS - ancho + 1)):
            celdas = {(pag, fila, col + i) for i in range(ancho)}
            if not celdas & ocupado:
                ocupado |= celdas
                puestas.append((c, pag, fila, col, ancho))
                break
    return puestas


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
    img = Image.new("RGBA", (ANCHO, ALTO), FONDO + (255,))
    capa(img, lambda d: d.ellipse((380, 380, 1560, 1560), fill=(42, 18, 51, 255)))

    franja = Image.new("RGBA", (1400, 210), (34, 34, 34, 255))
    franja = franja.rotate(12, expand=True, resample=Image.BICUBIC)
    grande = Image.new("RGBA", img.size, (0, 0, 0, 0))
    grande.paste(franja, (600 - franja.width // 2, 575 - franja.height // 2))
    img.alpha_composite(grande)

    def puntos(d):
        for x in range(576, 1080, 32):
            for y in range(16, 200, 32):
                d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=BLANCO + (31,))
    capa(img, puntos)

    return img


def degradado(ancho, alto):
    columna = Image.new("RGBA", (1, alto))
    for y in range(alto):
        t = y / max(1, alto - 1)
        columna.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in
                                       zip((38, 38, 38), (74, 28, 86))) + (255,))
    return columna.resize((ancho, alto))


def recortar(imagen, ancho, alto, visible):
    """Encuadra desde la cabeza mostrando al menos la fracción `visible`."""
    imagen = imagen.convert("RGBA")
    caja = imagen.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    if caja:
        imagen = imagen.crop(caja)
    cubrir = max(ancho / imagen.width, alto / imagen.height)
    escala = min(cubrir, alto / (imagen.height * visible))
    imagen = imagen.resize((max(1, round(imagen.width * escala)),
                            max(1, round(imagen.height * escala))), Image.LANCZOS)
    # Centrar por donde está el cuerpo, no por el borde de la imagen
    columnas = list(imagen.getchannel("A").resize((imagen.width, 1), Image.BOX).getdata())
    centro = sum(x * v for x, v in enumerate(columnas)) / (sum(columnas) or 1)
    x = round(ancho / 2 - centro)
    if imagen.width >= ancho:
        x = min(0, max(ancho - imagen.width, x))
    capa_img = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    capa_img.paste(imagen, (x, max(0, (alto - imagen.height) // 2)))
    lienzo = degradado(ancho, alto)
    lienzo.alpha_composite(capa_img)
    return lienzo


def ajustar(d, texto, peso, tam, minimo, ancho):
    """Achica la letra y, si no alcanza, recorta el texto."""
    while tam > minimo and d.textlength(texto, font=inter(tam, peso)) > ancho:
        tam -= 1
    fuente = inter(tam, peso)
    while len(texto) > 4 and d.textlength(texto, font=fuente) > ancho:
        texto = texto.rstrip("…")[:-1].rstrip() + "…"
    return texto, fuente


def casilla(img, c, x, y, ancho, alto, foto):
    es_lote = c["tipo"] == "lote"
    img.paste(recortar(foto, ancho, alto - PIE, 0.85 if es_lote else 0.68), (x, y))
    d = ImageDraw.Draw(img)
    arriba = y + alto - PIE
    d.rectangle((x, arriba, x + ancho - 1, y + alto - 1), fill=MORADO)
    libre = ancho - 20

    nombre, fuente = ajustar(d, c["nombre"], "SemiBold", 20, 15, libre)
    d.text((x + 10, arriba + 15), nombre, font=fuente, fill=BLANCO, anchor="lm")
    precio = f"{miles(c['precio'])} pavos"
    d.text((x + 10, arriba + 38), precio, font=inter(25, "ExtraBold"), fill=BLANCO, anchor="lm")

    salida = c["sale"].astimezone(ZONA)
    detalle = f"Sale {salida.day} {MESES[salida.month - 1][:3]}"
    if not es_lote and c["con_lote"]:
        detalle = f"Lote {miles(c['con_lote'])} · {detalle}"
    detalle, fuente = ajustar(d, detalle, "Medium", 16, 13, libre)
    d.text((x + 10, arriba + 61), detalle, font=fuente, fill=BLANCO, anchor="lm")


def logo(tam):
    marca = Image.open(RAIZ / "marca" / "logo.jpg").convert("RGBA").resize((tam, tam), Image.LANCZOS)
    mascara = Image.new("L", (tam * 4, tam * 4), 0)
    ImageDraw.Draw(mascara).ellipse((0, 0, tam * 4 - 1, tam * 4 - 1), fill=255)
    marca.putalpha(mascara.resize((tam, tam), Image.LANCZOS))
    return marca


def pagina(dia, puestas, fotos, numero, total):
    img = fondo()
    img.alpha_composite(logo(140), (MARGEN, 36))
    d = ImageDraw.Draw(img)
    titulo = bebas(112)
    d.text((196, 30), "TIENDA ", font=titulo, fill=BLANCO)
    d.text((196 + d.textlength("TIENDA ", font=titulo), 30), "DE HOY", font=titulo, fill=MORADO)
    d.text((198, 132), f"{dia.day} DE {MESES[dia.month - 1].upper()}", font=bebas(52), fill=BLANCO)

    ancho_col = (ANCHO - 2 * MARGEN - (COLUMNAS - 1) * SEP) // COLUMNAS
    alto = (ABAJO - ARRIBA - (FILAS - 1) * SEP) // FILAS
    for c, pag, fila, col, span in puestas:
        if pag == numero:
            casilla(img, c, MARGEN + col * (ancho_col + SEP), ARRIBA + fila * (alto + SEP),
                    span * ancho_col + (span - 1) * SEP, alto, fotos[c["imagen"]])
    pie = "@pavosgonicaragua · Pedí la tuya por mensaje"
    d.text((ANCHO // 2, 1312), pie, font=inter(28, "SemiBold"), fill=BLANCO, anchor="mm")
    return img.convert("RGB")


def elegir_autos(datos, cuantos=3):
    """Hasta 3 carrocerías de la tienda: primero las que entraron hoy."""
    hoy = fecha(datos["date"]).date()
    autos = {}
    for oferta in datos["entries"]:
        cuerpos = [a for a in oferta.get("cars") or []
                   if (a.get("type") or {}).get("value", "").lower() in ("body", "carbody")]
        if not cuerpos:
            continue
        auto = cuerpos[0]
        imagen = (auto.get("images") or {}).get("large") or render(oferta)
        if not imagen:
            continue
        nuevo = {"nombre": auto["name"], "imagen": imagen, "precio": oferta["finalPrice"],
                 "sale": fecha(oferta["outDate"]), "entra": fecha(oferta["inDate"])}
        # Si el mismo auto está en varias ofertas, vale la más barata
        if auto["name"] not in autos or nuevo["precio"] < autos[auto["name"]]["precio"]:
            autos[auto["name"]] = nuevo
    orden = sorted(autos.values(), key=lambda a: (a["entra"].date() != hoy, -a["precio"], a["nombre"]))
    return orden[:cuantos]


def contener(imagen, ancho, alto):
    """El auto entero, centrado, sin recortarlo."""
    imagen = imagen.convert("RGBA")
    caja = imagen.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    if caja:
        imagen = imagen.crop(caja)
    escala = min((ancho - 40) / imagen.width, (alto - 24) / imagen.height)
    imagen = imagen.resize((max(1, round(imagen.width * escala)),
                            max(1, round(imagen.height * escala))), Image.LANCZOS)
    # Las imágenes de autos vienen cortadas a la derecha: difuminar ese borde
    alfa = imagen.getchannel("A")
    corte = alfa.crop((imagen.width - 2, 0, imagen.width, imagen.height))
    if sum(v > 128 for v in corte.getdata()) > imagen.height * 0.3:
        zona = round(imagen.width * 0.22)
        rampa = Image.new("L", (imagen.width, 1), 255)
        for i in range(zona):
            rampa.putpixel((imagen.width - zona + i, 0), round(255 * (1 - (i + 1) / zona)))
        imagen.putalpha(ImageChops.multiply(alfa, rampa.resize(imagen.size)))
    lienzo = degradado(ancho, alto)
    lienzo.alpha_composite(imagen, ((ancho - imagen.width) // 2, (alto - imagen.height) // 2))
    return lienzo


def pagina_autos(dia, autos, fotos):
    img = fondo()
    img.alpha_composite(logo(140), (MARGEN, 36))
    d = ImageDraw.Draw(img)
    titulo = bebas(112)
    d.text((196, 30), "AUTOS ", font=titulo, fill=BLANCO)
    d.text((196 + d.textlength("AUTOS ", font=titulo), 30), "DE HOY", font=titulo, fill=MORADO)
    d.text((198, 132), f"{dia.day} DE {MESES[dia.month - 1].upper()}", font=bebas(52), fill=BLANCO)

    ancho = ANCHO - 2 * MARGEN
    alto = (ABAJO - ARRIBA - 2 * SEP) // 3
    barra = 78
    for n, a in enumerate(autos):
        y = ARRIBA + n * (alto + SEP)
        img.paste(contener(fotos[a["imagen"]], ancho, alto - barra), (MARGEN, y))
        base = y + alto - barra
        d.rectangle((MARGEN, base, MARGEN + ancho - 1, y + alto - 1), fill=MORADO)
        salida = a["sale"].astimezone(ZONA)
        precio = f"{miles(a['precio'])} pavos"
        libre = ancho - 60 - d.textlength(precio, font=inter(40, "ExtraBold"))
        nombre, fuente = ajustar(d, a["nombre"], "SemiBold", 32, 22, libre)
        d.text((MARGEN + 20, base + 26), nombre, font=fuente, fill=BLANCO, anchor="lm")
        d.text((MARGEN + 20, base + 58), f"Sale {salida.day} {MESES[salida.month - 1][:3]}",
               font=inter(20, "Medium"), fill=BLANCO, anchor="lm")
        d.text((MARGEN + ancho - 20, base + barra // 2), precio,
               font=inter(40, "ExtraBold"), fill=BLANCO, anchor="rm")
    d.text((ANCHO // 2, 1312), "@pavosgonicaragua · Pedí el tuyo por mensaje",
           font=inter(28, "SemiBold"), fill=BLANCO, anchor="mm")
    return img.convert("RGB")


def texto_publicacion(dia):
    return (
        f"🛒 Tienda de Fortnite · {dia.day} de {MESES[dia.month - 1]}\n\n"
        "¿Cuál te llevás? Escribinos por mensaje.\n"
        "⚡ Entrega en menos de 24 hrs\n"
        "💳 PayPal, transferencia o depósito\n"
        "⏳ En tu primera compra hay una espera de 48 hrs por regla del juego\n\n"
        "#fortnite #fortnitenicaragua #tiendafortnite #pavos #nicaragua"
    )


def descargar_foto(url):
    if not url.startswith("https://fortnite-api.com/"):
        raise ValueError(f"Origen de imagen no esperado: {url}")
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return Image.open(io.BytesIO(r.content))


def main():
    datos = descargar_tienda()
    dia = fecha(datos["date"]).date()
    casillas = elegir_casillas(datos)
    paginas = cuantas_paginas(casillas, dia)
    print("En la tienda:", len(casillas), "casillas; de hoy:",
          sum(c["entra"].date() == dia for c in casillas), "; imágenes:", paginas)
    fotos, disponibles = {}, []
    for c in casillas:
        # Descargar solo hasta llenar la cuadrícula
        if len(acomodar(disponibles + [c], paginas)) == len(disponibles):
            continue
        try:
            fotos[c["imagen"]] = descargar_foto(c["imagen"])
            disponibles.append(c)
        except Exception as error:
            print(f"Sin imagen para {c['nombre']}: {error}")
    if not disponibles:
        sys.exit("No hay skins con imagen. No se genera nada.")

    carpeta = RAIZ / "publicaciones" / dia.isoformat()
    carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta.glob("*.jpg"):
        viejo.unlink()
    puestas = acomodar(disponibles, paginas)
    total = 1 + max(p for _, p, _, _, _ in puestas)
    for n in range(total):
        pagina(dia, puestas, fotos, n, total).save(carpeta / f"{n + 1}.jpg", quality=92)
        print("Creada", (carpeta / f"{n + 1}.jpg").relative_to(RAIZ))
    (carpeta / "texto.txt").write_text(texto_publicacion(dia), encoding="utf-8")
    resumen = [{**c, "sale": c["sale"].isoformat(), "entra": c["entra"].isoformat()}
               for c in disponibles]
    (carpeta / "datos.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
