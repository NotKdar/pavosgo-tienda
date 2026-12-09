"""Comprueba la conexión con Buffer. Solo lee: no crea ninguna publicación."""
import json
import os
import sys

import requests


def pedir(consulta):
    r = requests.post(
        "https://api.buffer.com",
        headers={"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"},
        json={"query": consulta},
        timeout=60,
    )
    datos = r.json()
    if r.status_code != 200 or datos.get("errors"):
        sys.exit(f"Buffer respondió {r.status_code}: {datos.get('errors')}")
    return datos["data"]


def verificar():
    for org in pedir("{ account { organizations { id } } }")["account"]["organizations"]:
        canales = pedir(
            '{ channels(input: {organizationId: "%s"}) { id name service isDisconnected } }' % org["id"]
        )["channels"]
        for c in canales:
            print("Canal:", c["service"], "|", c["name"], "| desconectado:", c["isDisconnected"])
    # Campos que acepta la API para cada red (esquema público)
    for tipo in ("CreatePostInput", "PostInputMetaData", "TikTokPostMetadataInput", "FacebookPostMetadataInput"):
        info = pedir(
            '{ __type(name: "%s") { inputFields { name type { kind name ofType { kind name } } } } }' % tipo
        )["__type"]
        print(tipo, json.dumps(info))


if __name__ == "__main__":
    verificar()
