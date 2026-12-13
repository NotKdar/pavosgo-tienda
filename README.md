# pavosgo-tienda

Publicación diaria de la tienda de Fortnite de @pavosgonicaragua (Instagram, Facebook y TikTok).

## Qué hace cada archivo

- `generar.py`: lee la tienda de fortnite-api.com y arma las imágenes del día (skins, autos y gestos), con el texto y el texto alternativo. Pone la imagen de cierre al final de cada carrusel. Ordena lo nuevo primero y, debajo, lo más deseado según Fortnite.GG.
- `formato_tiktok.py`: crea la versión 9:16 (1080x1920) de cada imagen, en `tiktok/`.
- `video.py`: arma el video de TikTok del día (6 s por imagen, audio lofi propio).
- `buffer.py`: envía a Instagram y Facebook por Buffer (imágenes) y a TikTok (video, entre semana). El sábado y el domingo TikTok no sale.
- `limpieza.py`: guarda solo los últimos 30 días en el repositorio.
- `marca/`: logo y la imagen de cierre. `fuentes/`: tipografías (licencia OFL).

## Horario

Cada día, `.github/workflows/tienda.yml` genera el contenido a las 6:07 p. m. (Managua) y publica a las 6:30 p. m. Hay respaldos cada pocos minutos; no repiten lo que ya salió.

## Secretos

- `BUFFER_API_KEY`: clave de Buffer.
- `reloj-pavosgo`: token del reloj externo (cron-job.org). Vence cerca de un año después de crearse; renovarlo antes.

## Carpetas de publicaciones

`publicaciones/AAAA-MM-DD/` (fecha UTC): `1.jpg`, `2.jpg`… (skins), `autos/`, `gestos/`, `tiktok/` (9:16), `video.mp4`, y los `texto.txt`, `alt.txt` y `buffer.json` de cada publicación. `buffer.json` guarda los números de Buffer ya enviados, para no repetir.

## Cambios importantes

- Los documentos de decisiones están en el Proyecto de Claude (`claude/reglas-de-calidad-11-dic.md`).
