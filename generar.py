"""Genera las 3 publicaciones diarias de Pavos Go Nicaragua: skins, autos y gestos (1080x1350)."""
import datetime as dt
import functools
import io
import html
import json
import random
import re
import sys
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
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


GG = "https://fortnite.gg/shop"
CABECERA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}


def clave(texto):
    """Nombre sin acentos, mayúsculas ni signos, para comparar entre sitios."""
    texto = unicodedata.normalize("NFKD", texto)
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in texto if not unicodedata.combining(c)).lower())


@functools.lru_cache(maxsize=1)
def popularidad():
    """Qué tan deseado es cada ítem según Fortnite.GG: {nombre: puntaje}. Vacío si falla.

    Puntaje: las más vendidas del día (pestaña Best Sellers) valen más de 2; el resto
    va de 0 a 1 según la calificación de la comunidad (votos), suavizada para que
    pocas votaciones no la inflen.
    """
    try:
        r = requests.get(GG, headers=CABECERA, timeout=30)
        r.raise_for_status()
        puntos = {}
        for trozo in r.text.split("<div class='fn-item'>")[1:]:
            n = re.search(r"class='fn-item-name'>([^<]*)<", trozo)
            v = re.search(r"data-total='(\d+)' data-sum='(\d+)'", trozo)
            if n and v:
                total, suma = int(v.group(1)), int(v.group(2))
                puntos[clave(html.unescape(n.group(1)))] = (suma + 400) / (4 * (total + 200))
        b = requests.get(GG, params={"type": "bestsellers"}, headers=CABECERA, timeout=30)
        b.raise_for_status()
        vendidos = [clave(html.unescape(x)) for x in re.findall(r"class='fn-item-name'>([^<]*)<", b.text)]
        for i, nombre in enumerate(vendidos):
            puntos[nombre] = 2 + (len(vendidos) - i) / 100
        print(f"Fortnite.GG: {len(puntos)} ítems con calificación, {len(vendidos)} más vendidos.")
        return puntos
    except Exception as error:
        print(f"::warning::Sin datos de popularidad de Fortnite.GG ({error}); orden normal.")
        return {}


def deseo(c, puntos):
    """Puntaje de una casilla (un lote usa el mejor de sus skins); None si no se encontró."""
    nombres = [c["nombre"]] + (c.get("trae") or [])
    vistos = [puntos[clave(n)] for n in nombres if clave(n) in puntos]
    return max(vistos) if vistos else None


def _firma(foto):
    """Miniatura 48x48 del recorte del personaje, para comparar dos imágenes."""
    foto = foto.convert("RGBA")
    caja = foto.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    if caja:
        foto = foto.crop(caja)
    foto = foto.resize((48, 48))
    fondo = Image.new("RGBA", foto.size, (128, 128, 128, 255))
    fondo.alpha_composite(foto)
    return np.asarray(fondo.convert("RGB"), dtype=float)


@functools.lru_cache(maxsize=None)
def _firma_url(url):
    return _firma(descargar_foto(url))


def parecidas(url_a, url_b):
    """True si dos imágenes son la misma (diferencia media bajo 8 de 255)."""
    return float(np.abs(_firma_url(url_a) - _firma_url(url_b)).mean()) < 8


def es_lego(item):
    """La foto 'featured' de algunas skins es su versión LEGO: es idéntica a la imagen LEGO del ítem."""
    imagenes = item.get("images") or {}
    destacada, lego = imagenes.get("featured"), imagenes.get("lego") or {}
    if not destacada or not lego:
        return False
    try:
        return any(parecidas(destacada, u) for u in lego.values() if u)
    except Exception as error:
        print(f"::warning::No se pudo revisar si {item['name']} es LEGO ({error}); se usa la foto normal.")
        return False


def foto_real(item, oferta, todas):
    """Foto de la skin que no sea LEGO: la render de su oferta o, si no, la de otra oferta que la trae."""
    destacada = (item.get("images") or {}).get("featured")
    ofertas = [oferta] + sorted((o for o in todas if o is not oferta and item["name"] in
                                 [i["name"] for i in o.get("brItems") or []]),
                                key=lambda o: len(o.get("brItems") or []))
    for o in ofertas:
        for r in ((o.get("newDisplayAsset") or {}).get("renderImages") or []):
            url = r.get("image")
            try:
                if url and not (destacada and parecidas(url, destacada)):
                    return url
            except Exception:
                continue
    return None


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
        if es_lego(item):
            imagen = foto_real(item, oferta, datos["entries"])
            print(f"Foto LEGO de {item['name']}: " + ("reemplazada por la render real." if imagen
                  else "no hay otra foto; la skin no se usa hoy."))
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
    orden = [c for numero in sorted(secciones, key=prioridad)
             for c in sorted(secciones[numero], key=lambda c: (c["tipo"] != "lote", c["nombre"]))]

    # Lo nuevo de hoy va primero; debajo, las más deseadas según Fortnite.GG
    puntos = popularidad()
    if not puntos:
        return orden
    nuevas = [c for c in orden if c["estreno"] or c["entra"].date() == hoy]
    resto = [c for c in orden if not (c["estreno"] or c["entra"].date() == hoy)]
    valor = {id(c): deseo(c, puntos) for c in resto}
    print("Skins con puntaje de popularidad:", sum(v is not None for v in valor.values()), "de", len(resto))
    posicion = {id(c): i for i, c in enumerate(resto)}
    resto.sort(key=lambda c: (valor[id(c)] is None, -(valor[id(c)] or 0), posicion[id(c)]))
    return nuevas + resto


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


def valores(imagen):
    """Píxeles de una imagen de una banda (compatible con Pillow nuevo y viejo)."""
    if hasattr(imagen, "get_flattened_data"):
        return list(imagen.get_flattened_data())
    return list(imagen.getdata())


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
    columnas = valores(imagen.getchannel("A").resize((imagen.width, 1), Image.BOX))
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


def encabezado(palabra, dia):
    """Logo, título, fecha e íconos de redes: iguales en las tres publicaciones."""
    img = fondo()
    img.alpha_composite(logo(140), (MARGEN, 36))
    d = ImageDraw.Draw(img)
    titulo = bebas(112)
    d.text((196, 30), palabra + " ", font=titulo, fill=BLANCO)
    d.text((196 + d.textlength(palabra + " ", font=titulo), 30), "DE HOY", font=titulo, fill=MORADO)
    d.text((198, 132), f"{dia.day} DE {MESES[dia.month - 1].upper()}", font=bebas(52), fill=BLANCO)
    redes(img, 52)
    return img


def cerrar(img):
    ImageDraw.Draw(img).text((ANCHO // 2, 1312), "@pavosgonicaragua",
                             font=inter(28, "SemiBold"), fill=BLANCO, anchor="mm")
    return img.convert("RGB")


def pagina(dia, puestas, fotos, numero, total):
    img = encabezado("SKINS", dia)

    ancho_col = (ANCHO - 2 * MARGEN - (COLUMNAS - 1) * SEP) // COLUMNAS
    alto = (ABAJO - ARRIBA - (FILAS - 1) * SEP) // FILAS
    for c, pag, fila, col, span in puestas:
        if pag == numero:
            casilla(img, c, MARGEN + col * (ancho_col + SEP), ARRIBA + fila * (alto + SEP),
                    span * ancho_col + (span - 1) * SEP, alto, fotos[c["imagen"]])
    return cerrar(img)


def nombres_de_ayer(dia, nombre):
    """Nombres (en orden) que salieron en el día anterior; vacío si no hay registro."""
    archivo = RAIZ / "publicaciones" / (dia - dt.timedelta(days=1)).isoformat() / nombre / "datos.json"
    try:
        return json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def orden_distinto(lista, ayer, fijos, semilla):
    """Si los repetidos de ayer salen en el mismo orden, los baraja (deja `fijos` al inicio)."""
    nombres = {x["nombre"] for x in lista}
    comunes = [n for n in ayer if n in nombres]
    if len(comunes) < 2:
        return lista

    def relativo(l):
        return [x["nombre"] for x in l if x["nombre"] in set(comunes)]
    if relativo(lista) != comunes:
        return lista
    rng = random.Random(semilla)
    for inicio in (fijos, 0):
        for _ in range(30):
            cola = lista[inicio:]
            rng.shuffle(cola)
            nueva = lista[:inicio] + cola
            if relativo(nueva) != comunes:
                return nueva
    return lista


def elegir_autos(datos, cuantos=3, ayer=()):
    """Hasta 3 carrocerías de la tienda: primero las que entraron hoy."""
    hoy = fecha(datos["date"]).date()
    autos = {}
    for oferta in datos["entries"]:
        cuerpos = [a for a in oferta.get("cars") or []
                   if (a.get("type") or {}).get("value", "").lower() in ("body", "carbody")]
        if not cuerpos:
            continue
        auto = cuerpos[0]
        imagen = render(oferta) or (auto.get("images") or {}).get("large")
        if not imagen:
            continue
        nuevo = {"nombre": auto["name"], "imagen": imagen, "precio": oferta["finalPrice"],
                 "sale": fecha(oferta["outDate"]), "entra": fecha(oferta["inDate"])}
        # Si el mismo auto está en varias ofertas, vale la más barata
        if auto["name"] not in autos or nuevo["precio"] < autos[auto["name"]]["precio"]:
            autos[auto["name"]] = nuevo
    orden = sorted(autos.values(), key=lambda a: (a["entra"].date() != hoy, -a["precio"], a["nombre"]))
    # Los que ya salieron ayer se cambian por otros; si no alcanzan, se repiten con otro orden
    nuevos = [a for a in orden if a["nombre"] not in ayer]
    repetidos = [a for a in orden if a["nombre"] in ayer]
    elegidos = (nuevos + repetidos)[:cuantos]
    fijos = sum(a["nombre"] not in ayer for a in elegidos)
    return orden_distinto(elegidos, list(ayer), fijos, hoy.isoformat())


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
    if sum(v > 128 for v in valores(corte)) > imagen.height * 0.3:
        zona = round(imagen.width * 0.22)
        rampa = Image.new("L", (imagen.width, 1), 255)
        for i in range(zona):
            rampa.putpixel((imagen.width - zona + i, 0), round(255 * (1 - (i + 1) / zona)))
        imagen.putalpha(ImageChops.multiply(alfa, rampa.resize(imagen.size)))
    lienzo = degradado(ancho, alto)
    lienzo.alpha_composite(imagen, ((ancho - imagen.width) // 2, (alto - imagen.height) // 2))
    return lienzo


def foto_auto(imagen, ancho, alto):
    """Auto completo: recorta la foto de la tienda (sin los íconos de la izquierda)."""
    if imagen.mode == "RGBA" and imagen.getchannel("A").getextrema()[0] < 200:
        return contener(imagen, ancho, alto)  # imagen sin fondo (respaldo)
    imagen = imagen.convert("RGB")
    w, h = imagen.size
    imagen = imagen.crop((round(w * 0.27), round(h * 0.09), w, round(h * 0.91)))
    # Entero: se ajusta al alto de la casilla sin recortar el auto
    ancho = round(imagen.width * alto / imagen.height)
    foto = imagen.resize((ancho, alto), Image.LANCZOS).convert("RGBA")
    # Fundir el borde derecho con el fondo de la casilla
    rampa = Image.new("L", (ancho, 1), 255)
    zona = round(ancho * 0.09)
    for i in range(zona):
        rampa.putpixel((ancho - zona + i, 0), round(255 * (1 - (i + 1) / zona) ** 1.6))
    foto.putalpha(rampa.resize((ancho, alto)))
    return foto


def icono(red, tam):
    """Ícono redondo morado con el símbolo en blanco (dibujado a 4x para suavizar)."""
    k = tam * 4
    img = Image.new("RGBA", (k, k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, k - 1, k - 1), fill=MORADO + (255,))
    b = BLANCO + (255,)
    if red == "instagram":
        m, g = k * 0.27, k * 0.065
        d.rounded_rectangle((m, m, k - m, k - m), radius=k * 0.13, outline=b, width=round(g))
        r = k * 0.11
        d.ellipse((k / 2 - r, k / 2 - r, k / 2 + r, k / 2 + r), outline=b, width=round(g))
        p = k * 0.035
        d.ellipse((k * 0.62 - p, k * 0.38 - p, k * 0.62 + p, k * 0.38 + p), fill=b)
    elif red == "facebook":
        f = inter(round(k * 0.62), "ExtraBold")
        d.text((k * 0.53, k * 0.56), "f", font=f, fill=b, anchor="mm")
    else:  # tiktok: nota musical
        g = k * 0.085
        x = k * 0.53
        d.rectangle((x - g / 2, k * 0.24, x + g / 2, k * 0.66), fill=b)
        r = k * 0.13
        d.ellipse((x - g / 2 - 2 * r + g, k * 0.66 - r, x + g / 2, k * 0.66 + r), outline=b, width=round(g))
        d.arc((x - k * 0.02, k * 0.06, x + k * 0.26, k * 0.38), start=90, end=180, fill=b, width=round(g))
    return img.resize((tam, tam), Image.LANCZOS)


def redes(img, y):
    tam, sep = 46, 12
    x = ANCHO - MARGEN - 3 * tam - 2 * sep
    for n, red in enumerate(("instagram", "facebook", "tiktok")):
        img.alpha_composite(icono(red, tam), (x + n * (tam + sep), y))


def pagina_autos(dia, autos, fotos):
    img = encabezado("AUTOS", dia)
    d = ImageDraw.Draw(img)
    ancho = ANCHO - 2 * MARGEN
    alto = (ABAJO - ARRIBA - 2 * SEP) // 3
    ancho_foto = round(alto * 1.62)
    for n, a in enumerate(autos):
        x, y = MARGEN, ARRIBA + n * (alto + SEP)
        img.alpha_composite(degradado(ancho, alto), (x, y))
        foto = foto_auto(fotos[a["imagen"]], ancho_foto, alto)
        img.alpha_composite(foto, (x, y))
        d = ImageDraw.Draw(img)
        tx = x + foto.width + 10
        libre = x + ancho - 24 - tx
        nombre, fuente = ajustar(d, a["nombre"], "SemiBold", 34, 22, libre)
        d.text((tx, y + 90), nombre, font=fuente, fill=BLANCO, anchor="lm")
        salida = a["sale"].astimezone(ZONA)
        d.text((tx, y + 134), f"Sale {salida.day} {MESES[salida.month - 1][:3]}",
               font=inter(22, "Medium"), fill=(220, 210, 228), anchor="lm")
        precio = f"{miles(a['precio'])} pavos"
        fp = inter(40, "ExtraBold")
        ancho_p = d.textlength(precio, font=fp) + 44
        d.rounded_rectangle((tx, y + 186, tx + ancho_p, y + 256), radius=14, fill=MORADO)
        d.text((tx + 22, y + 221), precio, font=fp, fill=BLANCO, anchor="lm")
    return cerrar(img)


def elegir_gestos(datos):
    """Gestos y bailes que se venden solos: primero los que entraron hoy."""
    hoy = fecha(datos["date"]).date()
    gestos = {}
    for oferta in datos["entries"]:
        items = oferta.get("brItems") or []
        otros = any(oferta.get(k) for k in ("tracks", "instruments", "cars", "legoKits"))
        if len(items) != 1 or otros or (items[0].get("type") or {}).get("value") != "emote":
            continue
        imagenes = items[0].get("images") or {}
        imagen = render(oferta) or imagenes.get("featured") or imagenes.get("icon")
        if not imagen:
            continue
        # La letra no tiene símbolos como la nota musical
        nombre = "".join(c for c in items[0]["name"] if unicodedata.category(c) != "So").strip()
        nuevo = {"nombre": nombre, "imagen": imagen, "precio": oferta["finalPrice"],
                 "sale": fecha(oferta["outDate"]), "entra": fecha(oferta["inDate"])}
        if nuevo["nombre"] not in gestos or nuevo["precio"] < gestos[nuevo["nombre"]]["precio"]:
            gestos[nuevo["nombre"]] = nuevo
    return sorted(gestos.values(), key=lambda g: (g["entra"].date() != hoy, -g["precio"], g["nombre"]))


def encajar(imagen, ancho, alto):
    """La figura entera, centrada, sin recortarla."""
    imagen = imagen.convert("RGBA")
    caja = imagen.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    if caja:
        imagen = imagen.crop(caja)
    escala = min((ancho - 16) / imagen.width, (alto - 16) / imagen.height)
    imagen = imagen.resize((max(1, round(imagen.width * escala)),
                            max(1, round(imagen.height * escala))), Image.LANCZOS)
    lienzo = degradado(ancho, alto)
    lienzo.alpha_composite(imagen, ((ancho - imagen.width) // 2, (alto - imagen.height) // 2))
    return lienzo


def pagina_gestos(dia, gestos, fotos):
    img = encabezado("GESTOS", dia)
    d = ImageDraw.Draw(img)
    ancho = (ANCHO - 2 * MARGEN - 2 * SEP) // 3
    alto = (ABAJO - ARRIBA - 2 * SEP) // 3
    barra = 96
    for n, g in enumerate(gestos):
        x = MARGEN + (n % 3) * (ancho + SEP)
        y = ARRIBA + (n // 3) * (alto + SEP)
        img.paste(encajar(fotos[g["imagen"]], ancho, alto - barra), (x, y))
        arriba = y + alto - barra
        d.rectangle((x, arriba, x + ancho - 1, y + alto - 1), fill=MORADO)
        nombre, fuente = ajustar(d, g["nombre"], "SemiBold", 26, 18, ancho - 24)
        d.text((x + 12, arriba + 19), nombre, font=fuente, fill=BLANCO, anchor="lm")
        d.text((x + 12, arriba + 50), f"{miles(g['precio'])} pavos", font=inter(32, "ExtraBold"),
               fill=BLANCO, anchor="lm")
        salida = g["sale"].astimezone(ZONA)
        d.text((x + 12, arriba + 79), f"Sale {salida.day} {MESES[salida.month - 1][:3]}",
               font=inter(19, "Medium"), fill=BLANCO, anchor="lm")
    return cerrar(img)


def mas_deseada(nombres):
    """De los ítems nuevos, el más deseado según Fortnite.GG; si no hay datos, el primero."""
    if not nombres:
        return None
    puntos = popularidad()
    return max(nombres, key=lambda n: puntos.get(clave(n), -1))  # empate: queda el primero


# Frases aprobadas por el dueño (13 dic). Se rotan según el día.
APERTURA_HOY = "Esto es lo que trae la tienda de hoy:"
APERTURA_NUEVAS = "Nuevas en la tienda de Fortnite:"
CIERRES = [
    "Si te gusta alguna, escribinos y te ayudamos.",
    "Escribinos y te decimos cómo llevártela.",
    "Pedí la tuya por mensaje.",
]


def texto_publicacion(dia, titulo="🛒 Skins de la tienda", destacada=None):
    """Texto de la publicación. Con una novedad, la apertura alterna y la línea 🆕 nombra solo a `destacada`."""
    indice = dia.toordinal()
    apertura = APERTURA_NUEVAS if destacada and indice % 2 == 1 else APERTURA_HOY
    cierre = CIERRES[indice % len(CIERRES)]
    aviso = f"🆕 {destacada} llega hoy a la tienda de Fortnite\n\n" if destacada else ""
    return (
        f"{titulo} · {dia.day} de {MESES[dia.month - 1]}\n\n"
        f"{apertura}\n\n"
        + aviso
        + f"{cierre}\n"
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


def agregar_cierre(carpeta):
    """Pone la imagen "Síguenos en nuestras redes" como última del carrusel."""
    cierre = RAIZ / "marca" / "seguir.jpg"
    if not cierre.exists():
        print("::warning::Falta marca/seguir.jpg; el carrusel sale sin imagen de cierre.")
        return
    n = len(list(carpeta.glob("*.jpg"))) + 1
    destino = carpeta / f"{n}.jpg"
    destino.write_bytes(cierre.read_bytes())
    print("Creada", destino.relative_to(RAIZ), "(cierre)")


def preparar(carpeta):
    carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta.glob("*.jpg"):
        viejo.unlink()
    return carpeta


def llega_hoy(oferta, dia):
    """La tienda entra a las 00:00 UTC, que en Nicaragua es las 18:00 del día anterior.
    Por eso la fecha se compara en hora de Managua, no en UTC."""
    return oferta["entra"].astimezone(ZONA).date() == dia


def extra(carpeta, lista, por_pagina, dibujar, publicacion, titulo, fotos, destacar=True):
    """Publicación de autos o gestos. Si no hay nada ese día, no deja imágenes."""
    preparar(carpeta)
    listos = []
    for a in lista:
        try:
            fotos[a["imagen"]] = descargar_foto(a["imagen"])
            listos.append(a)
        except Exception as error:
            print(f"Sin imagen para {a['nombre']}: {error}")
    for n in range(0, len(listos), por_pagina):
        destino = carpeta / f"{n // por_pagina + 1}.jpg"
        dibujar(publicacion, listos[n:n + por_pagina], fotos).save(destino, quality=92)
        print("Creada", destino.relative_to(RAIZ))
    (carpeta / "datos.json").write_text(
        json.dumps([a["nombre"] for a in listos], ensure_ascii=False), encoding="utf-8")
    if listos:
        agregar_cierre(carpeta)
    nuevos = [a["nombre"] for a in listos if llega_hoy(a, publicacion)] if destacar else []
    (carpeta / "texto.txt").write_text(
        texto_publicacion(publicacion, titulo, mas_deseada(nuevos)), encoding="utf-8")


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

    carpeta = preparar(RAIZ / "publicaciones" / dia.isoformat())
    # La fecha que se muestra es la de Nicaragua el día que se publica
    publicacion = dt.datetime.now(ZONA).date()
    puestas = acomodar(disponibles, paginas)
    total = 1 + max(p for _, p, _, _, _ in puestas)
    for n in range(total):
        pagina(publicacion, puestas, fotos, n, total).save(carpeta / f"{n + 1}.jpg", quality=92)
        print("Creada", (carpeta / f"{n + 1}.jpg").relative_to(RAIZ))
    agregar_cierre(carpeta)
    nuevas = [c["nombre"] for c in disponibles if c["tipo"] == "skin" and llega_hoy(c, publicacion)]
    (carpeta / "texto.txt").write_text(
        texto_publicacion(publicacion, destacada=mas_deseada(nuevas)), encoding="utf-8")
    resumen = [{**c, "sale": c["sale"].isoformat(), "entra": c["entra"].isoformat()}
               for c in disponibles]
    (carpeta / "datos.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

    # Si autos o gestos fallan, las skins igual salen
    ayer_autos = nombres_de_ayer(dia, "autos")
    ayer_gestos = nombres_de_ayer(dia, "gestos")

    def gestos_de_hoy(d):
        elegidos = elegir_gestos(d)[:18]
        de_hoy = sum(g["entra"].date() == dia for g in elegidos)
        return orden_distinto(elegidos, ayer_gestos, de_hoy, dia.isoformat())

    for nombre, elegir, por_pagina, dibujar, titulo in (
            ("autos", lambda d: elegir_autos(d, ayer=ayer_autos), 3, pagina_autos, "🏎️ Autos de la tienda"),
            ("gestos", gestos_de_hoy, 9, pagina_gestos, "🕺 Gestos y bailes")):
        try:
            extra(carpeta / nombre, elegir(datos), por_pagina, dibujar, publicacion, titulo, fotos,
                  destacar=nombre != "autos")
        except Exception as error:
            print(f"::warning::No se pudo armar {nombre}: {error}")
            preparar(carpeta / nombre)

if __name__ == "__main__":
    main()
