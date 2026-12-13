# pavosgo-tienda

Publicación automática de la tienda de Fortnite de Pavos Go Nicaragua: Instagram (@pavosgonicaragua), Facebook (Pavos Go Nicaragua) y TikTok (@pavosgonic).

Todo corre solo en GitHub Actions y Buffer. No depende de ninguna conversación con Claude.

## Cómo funciona cada día

1. **6:07 p. m. (Managua):** GitHub Actions genera las imágenes de skins, autos y gestos, con su formato 9:16 para TikTok, y el video de TikTok.
2. **Se guarda en el repositorio** (con la fecha UTC del día).
3. **6:30 p. m.:** `buffer.py` envía a Instagram y Facebook (imágenes) y a TikTok (video, solo entre semana).
4. **Respaldos:** otras corridas hasta las 9:17 p. m. reintentan lo que falló. No repiten lo que ya salió (`buffer.json`).
5. **Reloj externo:** cron-job.org dispara la corrida a las 6:10 p. m. por si GitHub se atrasa.

## Archivos

| Archivo | Qué hace |
|---|---|
| `generar.py` | Lee la tienda (fortnite-api.com), arma las imágenes y los textos. Lo nuevo va primero; debajo, lo más deseado según Fortnite.GG. |
| `formato_tiktok.py` | Crea la versión 9:16 (1080x1920) en `tiktok/`. |
| `video.py` | Video de TikTok: todas las imágenes del día, 6 s cada una, audio lofi propio. |
| `buffer.py` | Envía por Buffer. Lleva el registro de lo enviado. |
| `limpieza.py` | Guarda solo los últimos 30 días en el repositorio. |
| `marca/` | Logo y la imagen de cierre ("Síguenos en nuestras redes"). |
| `fuentes/` | Tipografías (licencia OFL). |

## Reglas vigentes

- **Imagen de cierre:** última imagen de cada carrusel.
- **Gestos:** no repiten el orden de ayer (si salen igual, se barajan; lo nuevo queda primero).
- **Autos:** no repiten los de ayer. Si no alcanzan, solo cambia el orden.
- **Skins:** lo nuevo primero; debajo, lo más deseado según Fortnite.GG (aproximación, no hay datos de ventas). Si Fortnite.GG no responde, sale el orden anterior.
- **Sin mínimo de ítems:** se publica aunque haya pocos.
- **Si Facebook falla:** la siguiente corrida regenera las imágenes y solo envía a Facebook.
- **Textos:**
  - Apertura rotativa: "Esto es lo que trae la tienda de hoy:" o, con novedades, "Nuevas en la tienda de Fortnite:".
  - Con novedades: "🆕 PO llega hoy a la tienda de Fortnite" (con más de tres: "A, B y N más llegan hoy").
  - Cierre rotativo entre tres frases.
- **TikTok:** un video por día entre semana. Sábado y domingo no sale; se publica a mano.
- **Formatos:** Instagram y Facebook 1080x1350 (4:5). TikTok 1080x1920 (9:16).

## Runbook (si algo falla)

- **Ver la corrida:** pestaña *Actions* del repositorio, workflow *Tienda diaria*. Los avisos aparecen como `::warning::` en el log.
- **Fortnite.GG no responde:** las skins salen en el orden anterior; no hace falta hacer nada.
- **Buffer rechaza una publicación:** queda en `fallos` y se reintenta en el siguiente respaldo.
- **Video no se crea:** TikTok no sale ese día; se reintenta. Revisar que el paso *Instalar ffmpeg* funcione.
- **Token del reloj (`reloj-pavosgo`):** vence cerca de un año después de crearse. Renovarlo en GitHub (Settings > Developer settings > Fine-grained tokens) y actualizarlo en cron-job.org.
- **Secreto de Buffer (`BUFFER_API_KEY`):** en Settings > Secrets > Actions del repositorio.

## Métricas

Plantilla semanal en el Proyecto de Claude: `claude/metricas-semanales.md` (Metricool, marca 8659644). Metricool todavía no devuelve datos de Instagram.
