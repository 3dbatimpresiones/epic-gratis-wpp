"""Banner estilo tienda Epic: tarjetas con portada, franja de estado, título y fecha."""
import io
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT = Path(__file__).parent / "fonts" / "Outfit.ttf"
BG, CARD, BLUE, WHITE, GREY = "#18181c", "#26262c", "#26bbff", "#ffffff", "#c8c8cc"
W, PAD, GAP = 2000, 44, 26


def fuente(tam, peso="Bold"):
    f = ImageFont.truetype(str(FONT), tam)
    f.set_variation_by_name(peso)
    return f


def bajar(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "epic-gratis-wpp"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return Image.open(io.BytesIO(r.read())).convert("RGB")
    except Exception:
        return None


def redondear(img, r):
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, *img.size), r, fill=255)
    img.putalpha(m)
    return img


def recortar_texto(d, txt, f, ancho):
    while d.textlength(txt, font=f) > ancho and len(txt) > 3:
        txt = txt[:-2].rstrip() + "…" if not txt.endswith("…") else txt[:-2] + "…"
    return txt


def generar(tarjetas, destino, navidad=False, diario=False):
    """tarjetas: dicts con titulo, imagen, franja, linea, activa(bool)."""
    tarjetas = tarjetas[:4] or [{"titulo": "Sin juegos gratis hoy", "imagen": "",
                                 "franja": "VOLVÉ PRONTO", "linea": "", "activa": False}]
    n = len(tarjetas)
    cw = (W - 2 * PAD - GAP * (n - 1)) // n
    ih = int(cw * 9 / 16)
    fh = 62
    alto = 130 + ih + fh + 150 + 70
    img = Image.new("RGB", (W, alto), BG)
    d = ImageDraw.Draw(img)

    # encabezado con ícono de regalo
    x, y = PAD, 44
    d.rounded_rectangle((x, y + 14, x + 40, y + 50), 4, outline=WHITE, width=4)
    d.rectangle((x - 3, y + 8, x + 43, y + 22), outline=WHITE, width=4)
    d.line((x + 20, y + 8, x + 20, y + 50), fill=WHITE, width=4)
    titulo = "Juegos gratis en Epic Games"
    d.text((x + 64, y + 2), titulo, font=fuente(48), fill=WHITE)
    if navidad:
        tx = x + 64 + d.textlength(titulo, font=fuente(48)) + 24
        fn = fuente(30, "SemiBold")
        etiqueta = "TEMPORADA NAVIDEÑA · un juego por día" if diario else "TEMPORADA NAVIDEÑA"
        d.rounded_rectangle((tx, y + 12, tx + d.textlength(etiqueta, font=fn) + 36, y + 58), 23, fill="#c0262d")
        d.text((tx + 18, y + 35), etiqueta, font=fn, fill=WHITE, anchor="lm")
    d.text((W - PAD - 84, y + 30), "GAMINGBAT", font=fuente(38),
           fill=WHITE, anchor="rm")
    logo = Path(__file__).parent / "logo" / "gamingbat.png"
    if logo.exists():
        lg = Image.open(logo).convert("RGBA").resize((72, 72), Image.LANCZOS)
        img.paste(lg, (W - PAD - 72, y - 6), lg)

    top = 130
    for i, t in enumerate(tarjetas):
        cx = PAD + i * (cw + GAP)
        portada = bajar(t["imagen"]) if t.get("imagen") else None
        bloque = Image.new("RGB", (cw, ih + fh), CARD)
        if portada:
            bloque.paste(ImageOps.fit(portada, (cw, ih), Image.LANCZOS), (0, 0))
        bd = ImageDraw.Draw(bloque)
        bd.rectangle((0, ih, cw, ih + fh), fill=BLUE if t["activa"] else CARD)
        bd.text((cw // 2, ih + fh // 2), t["franja"], font=fuente(32, "SemiBold"),
                fill="#101014" if t["activa"] else WHITE, anchor="mm")
        img.paste(bloque, (cx, top), redondear(bloque.copy().convert("RGBA"), 22))

        ty = top + ih + fh + 34
        centro = not t["activa"] and not t["titulo"]
        if t["titulo"]:
            ft = fuente(40)
            d.text((cx, ty), recortar_texto(d, t["titulo"], ft, cw), font=ft, fill=WHITE)
        if t["linea"]:
            fl = fuente(34, "Regular")
            if centro:
                d.text((cx + cw // 2, ty + 20), t["linea"], font=fl, fill=GREY, anchor="mt")
            else:
                d.text((cx, ty + 58), recortar_texto(d, t["linea"], fl, cw), font=fl, fill=GREY)
    img.save(destino, "JPEG", quality=92)
    return destino
