# pavosgo-tienda

Publicación diaria "Tienda de hoy" de @pavosgonicaragua.

- `generar.py`: lee la tienda en Fortnite-API y dibuja de 1 a 3 imágenes en `publicaciones/AAAA-MM-DD/`.
- `publicar.py`: las publica en el feed de Instagram si existe el secreto `IG_TOKEN`.
- Se ejecuta todos los días y publica a las 6:30 p. m. de Managua (`.github/workflows/tienda.yml`).
