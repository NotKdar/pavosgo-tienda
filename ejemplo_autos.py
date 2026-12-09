import generar as g
from PIL import Image
base = "https://fortnite-api.com/images/cosmetics/"
urls = [base+"cars/carbody_condormotor/large.png", base+"cars/carbody_condormotor/small.png",
        base+"cars/carskin_condormotorlivery01/large.png",
        base+"br/newdisplayassets/7ec3aa4720739dca/renderimage_0.png",
        base+"br/newdisplayassets/c6adb39d690cc634/renderimage_0.png"]
for n, u in enumerate(urls):
    im = g.descargar_foto(u)
    print("TAM", n, im.size, im.mode, u)
    im.convert("RGBA").save(f"m{n}.png")
