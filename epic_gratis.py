"""Detecta juegos gratis de Epic Games y arma el aviso para WhatsApp.

Salidas:
  docs/index.html  -> página con el mensaje, botón Copiar y botón Abrir WhatsApp
  state.json       -> juegos ya avisados (para no repetir)
  aviso.md         -> solo si hay juegos nuevos (el workflow lo usa para abrir un issue)
Sin dependencias externas.
"""
import hashlib
import html
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import banner

API = ("https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions"
       "?locale=es-ES&country=AR&allowCountries=AR")
STORE = "https://store.epicgames.com/es-ES"
BASE = Path(__file__).parent
STATE = BASE / "state.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "usuario/epic-gratis-wpp")
PAGE_URL = f"https://{REPO.split('/')[0].lower()}.github.io/{REPO.split('/')[1]}/"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/"


ARG = timezone(timedelta(hours=-3))
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def fecha(iso, ahora=None):
    """'hoy a las 13:00', 'mañana a las 13:00' o 'el viernes 12/12 a las 13:00' (hora ARG)."""
    d = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ARG)
    hoy = (ahora or datetime.now(ARG)).astimezone(ARG).date()
    hora = d.strftime("%H:%M")
    dif = (d.date() - hoy).days
    if dif == 0:
        return f"hoy a las {hora}"
    if dif == 1:
        return f"mañana a las {hora}"
    return f"el {DIAS[d.weekday()]} {d.strftime('%d/%m')} a las {hora}"


def slug_de(el):
    for m in (el.get("catalogNs") or {}).get("mappings") or []:
        if m.get("pageSlug"):
            return m["pageSlug"]
    for m in el.get("offerMappings") or []:
        if m.get("pageSlug"):
            return m["pageSlug"]
    s = el.get("productSlug") or ""
    return s.split("/")[0] if s and s != "[]" else ""


def imagen_de(el):
    imgs = {i.get("type"): i.get("url") for i in el.get("keyImages") or []}
    for t in ("OfferImageWide", "DieselStoreFrontWide", "featuredMedia", "Thumbnail"):
        if imgs.get(t):
            return imgs[t]
    return next(iter(imgs.values()), "")


def ofertas(el, clave):
    promos = el.get("promotions") or {}
    for grupo in promos.get(clave) or []:
        for o in grupo.get("promotionalOffers") or []:
            if (o.get("discountSetting") or {}).get("discountPercentage") == 0:
                yield o


def obtener():
    req = urllib.request.Request(API, headers={"User-Agent": "epic-gratis-wpp"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    els = data["data"]["Catalog"]["searchStore"]["elements"]
    ahora, proximos = [], []
    for el in els:
        slug = slug_de(el)
        base = {
            "id": el.get("id"),
            "titulo": el.get("title", "").strip(),
            "link": f"{STORE}/p/{slug}" if slug else f"{STORE}/free-games",
            "imagen": imagen_de(el),
        }
        for o in ofertas(el, "promotionalOffers"):
            ahora.append({**base, "hasta": o["endDate"], "inicio": o["startDate"]})
            break
        for o in ofertas(el, "upcomingPromotionalOffers"):
            proximos.append({**base, "desde": o["startDate"]})
            break
    return ahora, proximos


def navidad(ahora, proximos):
    """Temporada navideña: diciembre, hasta el 10 de enero, o si hay juegos misteriosos."""
    hoy = datetime.now(ARG)
    return (hoy.month == 12 or (hoy.month == 1 and hoy.day <= 10)
            or any(es_misterio(j) for j in ahora + proximos))


def es_diario(ahora):
    """True si el regalo activo dura ~1 día (rotación diaria de la maratón)."""
    def h(j):
        f = lambda x: datetime.fromisoformat(x.replace("Z", "+00:00"))
        return (f(j["hasta"]) - f(j["inicio"])).total_seconds() / 3600
    return any(h(j) <= 36 for j in ahora)


def mensaje(ahora, proximos):
    if navidad(ahora, proximos):
        l = ["🎄 *JUEGOS GRATIS EN EPIC GAMES* 🎄", (
             "🎁 *Temporada navideña:* todos los días a las 13:00 Epic regala un juego distinto. "
             "¡Entrá cada día a reclamarlo!" if es_diario(ahora) else
             "🎁 *Temporada navideña:* Epic arrancó con sus regalos misteriosos. "
             "¡Atentos al grupo, avisamos cada juego nuevo!"), ""]
    else:
        l = ["🎮 *JUEGOS GRATIS EN EPIC GAMES* 🎮", ""]
    for j in ahora:
        l += [f"✅ *{j['titulo']}*", f"⏳ Gratis hasta {fecha(j['hasta'])} (hora ARG)",
              f"👉 {j['link']}", ""]
    if proximos:
        l.append("🔜 *Próximamente:*")
        for j in proximos:
            nombre = "Juego misterioso 🎁" if es_misterio(j) else j["titulo"]
            l.append(f"• {nombre} — se desbloquea {fecha(j['desde'])}")
        l.append("")
    l.append("Reclamalo antes de que termine y queda tuyo para siempre 🙌")
    return "\n".join(l)


def es_misterio(j):
    return "mystery" in j["titulo"].lower() or "misterio" in j["titulo"].lower()


def tarjetas_banner(ahora, proximos):
    t = [{"titulo": j["titulo"], "imagen": j["imagen"], "franja": "GRATIS AHORA",
          "linea": f"Gratis hasta {fecha(j['hasta'])} (hora ARG)", "activa": True} for j in ahora]
    for j in proximos:
        m = es_misterio(j)
        t.append({"titulo": "" if m else j["titulo"], "imagen": j["imagen"],
                  "franja": "JUEGO MISTERIOSO" if m else "PRÓXIMAMENTE",
                  "linea": f"Se desbloquea {fecha(j['desde'])}", "activa": False})
    return t


def pagina(texto, version, proximo, clave):
    wa = "https://wa.me/?text=" + urllib.parse.quote(texto)
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Juegos gratis Epic · aviso WhatsApp</title>
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="favicon.png"><link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="theme-color" content="#0b0f1a">
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;700&display=swap" rel="stylesheet">
<style>
body{{font-family:Outfit,sans-serif;background:#0b0f1a;color:#eef;padding:20px;max-width:760px;margin:auto}}
h1{{font-size:22px}} img{{width:100%;border-radius:14px}}
pre{{white-space:pre-wrap;background:#141a2b;padding:14px;border-radius:12px;font-family:inherit}}
.btns{{display:flex;gap:10px;flex-wrap:wrap}}
button,a.b{{flex:1;padding:14px;border:0;border-radius:12px;font:700 16px Outfit;cursor:pointer;text-align:center;text-decoration:none;color:#fff;background:#2b6cff}}
.wa{{background:#25d366!important;color:#04210f!important}} small{{opacity:.7}}
.estado{{background:#141a2b;padding:12px;border-radius:12px}}
.cuenta{{margin-top:12px;text-align:center;font-size:20px;background:#141a2b;padding:14px;border-radius:12px}}
.cuenta b{{font-size:30px;color:#26bbff;font-variant-numeric:tabular-nums;display:block}}
</style></head><body>
<h1>🎮 Juegos gratis en Epic Games</h1>
<img id="ban" src="banner.jpg?v={version}" alt="Banner juegos gratis">
<div id="cuenta" class="cuenta" data-hasta="{proximo}" data-clave="{clave}"></div>
<div class="btns" style="margin-top:12px">
<button class="wa" id="copy">📋 Copiar para WhatsApp</button>
<a class="b" href="banner.jpg?v={version}" download="juegos-gratis-epic.jpg">⬇ Descargar banner</a></div>
<p id="estado" class="estado">Paso 1: tocá «Copiar». Pegá el texto en WhatsApp y volvé a esta pestaña: se copia el banner solo.</p>
<h2>Mensaje para el grupo</h2><pre id="t">{html.escape(texto)}</pre>
<div class="btns"><a class="b" href="{wa}">Abrir WhatsApp (solo texto)</a></div>

<script>
const txt=document.getElementById('t').innerText, est=document.getElementById('estado');
const cu=document.getElementById('cuenta'), hasta=cu.dataset.hasta?new Date(cu.dataset.hasta):null;
const dd=n=>String(n).padStart(2,'0');
let buscando=false;
async function buscarNuevo(){{
  try{{
    const d=await (await fetch('data.json?t='+Date.now(),{{cache:'no-store'}})).json();
    if(d.clave!==cu.dataset.clave) location.reload();
  }}catch(e){{}}
}}
function tic(){{
  if(!hasta){{ cu.style.display='none'; return; }}
  const ms=hasta-Date.now();
  if(ms<=0){{
    cu.innerHTML=ms>-30*60000
      ?'🎁 ¡Epic ya liberó el nuevo juego!<b>Actualizando banner…</b><small>tarda unos minutos, la página se recarga sola</small>'
      :'⚠️ El banner y el mensaje de abajo son del juego anterior<b>Actualización demorada</b><small>no los compartas todavía; se recarga sola cuando esté lista</small>';
    if(!buscando){{ buscando=true; buscarNuevo(); setInterval(buscarNuevo,60000); }}
    return;
  }}
  const s=Math.floor(ms/1000), d=Math.floor(s/86400);
  cu.innerHTML='⏳ Próximo juego en<b>'+(d?d+'d ':'')+dd(Math.floor(s%86400/3600))+':'+dd(Math.floor(s%3600/60))+':'+dd(s%60)+'</b>';
}}
tic(); setInterval(tic,1000);
let falta=false;
async function pngBanner(){{
  const img=document.getElementById('ban'); await img.decode();
  const c=document.createElement('canvas'); c.width=img.naturalWidth; c.height=img.naturalHeight;
  c.getContext('2d').drawImage(img,0,0);
  return new Promise(r=>c.toBlob(r,'image/png'));
}}
async function copiarBanner(){{
  if(!falta) return;
  try{{
    await navigator.clipboard.write([new ClipboardItem({{'image/png':pngBanner()}})]);
    falta=false; est.textContent='✅ Banner copiado. Pegalo en WhatsApp (Ctrl+V).';
  }}catch(e){{ est.textContent='No pude copiar la imagen: tocá la pantalla o usá «Descargar banner».'; }}
}}
document.getElementById('copy').onclick=async()=>{{
  await navigator.clipboard.writeText(txt); falta=true;
  est.textContent='✅ Texto copiado. Pegalo en WhatsApp y volvé a esta pestaña para copiar el banner.';
}};
window.addEventListener('focus',()=>setTimeout(copiarBanner,150));
document.addEventListener('visibilitychange',()=>{{ if(!document.hidden) setTimeout(copiarBanner,150); }});
document.addEventListener('click',e=>{{ if(e.target.id!=='copy') copiarBanner(); }});
if('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js');
</script>
</body></html>"""


def main():
    ahora, proximos = obtener()
    texto = mensaje(ahora, proximos)
    (BASE / "docs").mkdir(exist_ok=True)
    version = hashlib.sha1((texto + str([j["imagen"] for j in ahora + proximos])).encode()).hexdigest()[:10]
    banner.generar(tarjetas_banner(ahora, proximos), BASE / "docs" / "banner.jpg",
                   navidad(ahora, proximos), es_diario(ahora))
    cambios = [j["desde"] for j in proximos] + [j["hasta"] for j in ahora]
    proximo = min(cambios, key=lambda x: datetime.fromisoformat(x.replace("Z", "+00:00"))) if cambios else ""
    clave = "|".join(sorted(f"{j['id']}:{j['hasta']}" for j in ahora))
    (BASE / "docs" / "data.json").write_text(json.dumps({"clave": clave, "proximo": proximo}), encoding="utf-8")
    (BASE / "docs" / "index.html").write_text(pagina(texto, version, proximo, html.escape(clave)), encoding="utf-8")

    vistos = set(json.loads(STATE.read_text("utf-8"))) if STATE.exists() else set()
    claves = {f"{j['id']}|{j['hasta']}" for j in ahora}
    nuevos = claves - vistos
    aviso = BASE / "aviso.md"
    if nuevos and ahora:
        wa = "https://wa.me/?text=" + urllib.parse.quote(texto)
        titulos = ", ".join(j["titulo"] for j in ahora)
        aviso.write_text(
            f"# Gratis en Epic: {titulos}\n\n"
            f"![banner]({RAW}docs/banner.jpg?v={version})\n\n"
            f"**[📲 Compartir banner + texto (desde el celu)]({PAGE_URL})** · "
            f"[Solo texto por WhatsApp]({wa})\n\n"
            f"```\n{texto}\n```\n", encoding="utf-8")
        print(f"NUEVOS: {titulos}")
    else:
        aviso.unlink(missing_ok=True)
        print("Sin novedades")
    STATE.write_text(json.dumps(sorted(vistos | claves), indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
