"""Solo lectura: estado de la historia en Facebook."""
from buffer import pedir
print("ESTADO", pedir('{ post(input: {id: "6b18a653afaac1d090bfb622"}) { status sentAt error { message } } }')["post"])
