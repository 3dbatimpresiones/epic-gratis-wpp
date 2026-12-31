"""Espera al próximo cambio de juego y actualiza apenas ocurre.

GitHub ejecuta los cron cada varias horas aunque digan */15, así que no se puede
depender de que uno caiga justo después de las 13:00. Cada ejecución que encuentra
un cambio cercano se queda esperándolo; si no entra en el límite de 6 h por job,
lanza otra ejecución que sigue la espera.
"""
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(__file__).parent / "docs" / "data.json"
VENTANA = 12 * 3600       # más lejos que esto: lo toma un cron posterior
MAX_ESPERA = 5 * 3600     # el job se corta a las 6 h
MARGEN = 45               # segundos después de la hora anunciada
INTENTOS = 25             # uno por minuto, por si Epic tarda en publicar


def leer():
    return json.loads(DATA.read_text("utf-8"))


def plan(proximo, ahora):
    """('nada' | 'esperar' | 'relevo', segundos a dormir)."""
    if not proximo:
        return "nada", 0
    falta = (datetime.fromisoformat(proximo.replace("Z", "+00:00")) - ahora).total_seconds() + MARGEN
    if falta > VENTANA:
        return "nada", 0
    if falta > MAX_ESPERA:
        return "relevo", MAX_ESPERA
    return "esperar", max(0, falta)


def main():
    antes = leer()
    accion, seg = plan(antes["proximo"], datetime.now(timezone.utc))
    print(f"Próximo cambio: {antes['proximo'] or 'sin fecha'} -> {accion} {seg / 60:.0f} min", flush=True)
    if accion == "nada":
        return
    time.sleep(seg)
    if accion == "relevo":
        subprocess.run(["gh", "workflow", "run", "epic.yml", "--ref", "main"], check=True)
        return
    for i in range(INTENTOS):
        r = subprocess.run(["bash", "actualizar.sh"])
        if r.returncode == 0 and leer()["clave"] != antes["clave"]:
            print("Actualizado")
            return
        print(f"Intento {i + 1}: Epic todavía no cambió (código {r.returncode})", flush=True)
        time.sleep(60)
    raise SystemExit("Epic no publicó el cambio a tiempo")


if __name__ == "__main__":
    main()
