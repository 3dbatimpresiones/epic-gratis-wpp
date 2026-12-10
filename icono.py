"""Genera los íconos de la app (docs/icon-*.png)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).parent
S = 1024


def fuente(t):
    f = ImageFont.truetype(str(BASE / "fonts" / "Outfit.ttf"), t)
    f.set_variation_by_name("Black")
    return f


def lienzo():
    g = Image.new("RGB", (S, S))
    px = g.load()
    a, b = (120, 60, 220), (20, 190, 220)   # violeta -> celeste (logo GAMINGBAT)
    for y in range(S):
        for x in range(S):
            t = (x + y) / (2 * S)
            px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    d = ImageDraw.Draw(g)
    W = "white"
    # caja de regalo
    cx, top = S // 2, 300
    d.rounded_rectangle((cx - 250, top + 110, cx + 250, top + 440), 36, fill=W)
    d.rounded_rectangle((cx - 290, top + 30, cx + 290, top + 140), 30, fill=W)
    d.rectangle((cx - 40, top + 30, cx + 40, top + 440), fill=(255, 70, 90))
    d.rectangle((cx - 250, top + 140, cx + 250, top + 160), fill=(225, 225, 240))
    # moño
    R = (255, 70, 90)
    d.ellipse((cx - 210, top - 110, cx - 10, top + 40), outline=R, width=46)
    d.ellipse((cx + 10, top - 110, cx + 210, top + 40), outline=R, width=46)
    d.ellipse((cx - 50, top - 20, cx + 50, top + 60), fill=R)
    d.text((cx, top + 560), "GRATIS", font=fuente(170), fill=W, anchor="mm")
    return g


def guardar(img, tam, nombre, redondo):
    i = img.resize((tam, tam), Image.LANCZOS)
    if redondo:
        m = Image.new("L", (tam, tam), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, tam, tam), tam // 5, fill=255)
        i = i.convert("RGBA"); i.putalpha(m)
    i.save(BASE / "docs" / nombre)


if __name__ == "__main__":
    g = lienzo()
    # maskable: contenido dentro del 80 % central
    mk = g.copy(); inner = g.resize((800, 800), Image.LANCZOS); mk.paste(inner, (112, 112))
    guardar(g, 192, "icon-192.png", True)
    guardar(g, 512, "icon-512.png", True)
    guardar(mk, 512, "icon-maskable.png", False)
    guardar(g, 180, "apple-touch-icon.png", False)
    guardar(g, 48, "favicon.png", True)
