"""Descarga los datos en datos/. Uso: python descargar.py

Vinos: X-Wines, de su Google Drive oficial (300 MB). Cervezas: recetas de BrewDog, de punkapi.dev.
"""
import hashlib
import json
import shutil
import urllib.request
from pathlib import Path

DATOS = Path(__file__).with_name("datos")
XWINES = {  # archivo: (id en Google Drive, SHA-256 publicado por los autores en INFO_Hashing.txt)
    "XWines_Full_100K_wines.zip": ("1my7LdDN2eNT7l7hJERH42EQ_TZikfrWu",
                                   "8bae1dfa7e35fa917e1284c467406817422bf82fac7d4f2fabc3c4d47af11065"),
    "XWines_Full_21M_ratings.zip": ("1tI-3XOoD4w_hYMGgj6OXU3EUI8xMQgj2",
                                    "a413529da701761ce82af14932984ea9a7cbb90b33d8c179402522df110f71ac"),
}


def abrir(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "practica-rai/1.0"}), timeout=60)


DATOS.mkdir(exist_ok=True)
for nombre, (drive, suma) in XWINES.items():
    ruta = DATOS / nombre
    if not ruta.exists():
        with abrir(f"https://drive.usercontent.google.com/download?id={drive}&export=download&confirm=t") as r:
            with ruta.open("wb") as f:
                shutil.copyfileobj(r, f)
    if hashlib.sha256(ruta.read_bytes()).hexdigest() != suma:
        raise SystemExit(f"{nombre} está incompleto o ha cambiado: bórralo y vuelve a ejecutar")
    print("correcto:", nombre)

cervezas, pagina = [], 1
while True:
    with abrir(f"https://punkapi.dev/api/v3/beers?page={pagina}&per_page=80") as r:
        lote = json.load(r)
    cervezas += lote
    if len(lote) < 80:
        break
    pagina += 1
for c in cervezas:
    c.pop("contributed_by", None)  # nombre de quien transcribió la receta: no hace falta
if len({c["id"] for c in cervezas}) != len(cervezas) or len(cervezas) < 415:
    raise SystemExit(f"BrewDog: se esperaban al menos 415 cervezas distintas y han llegado {len(cervezas)}")
(DATOS / "brewdog.json").write_text(json.dumps(cervezas, ensure_ascii=False, indent=1), encoding="utf-8")
print("correcto: brewdog.json,", len(cervezas), "cervezas")
