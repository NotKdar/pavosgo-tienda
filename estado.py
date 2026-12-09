"""Solo lectura: estado de los envíos de hoy en Buffer."""
import json
from pathlib import Path

from buffer import pedir

for archivo in sorted(Path("publicaciones").glob("*/buffer.json")):
    for red, numero in json.loads(archivo.read_text()).items():
        print("Estado", red, pedir('{ post(input: {id: "%s"}) { status sentAt externalLink error { message } } }' % numero)["post"])
