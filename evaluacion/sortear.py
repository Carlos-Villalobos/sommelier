"""Sortea comidas de las categorías de Wikipedia en español. Uso: python sortear.py [2026 | 2027]

De cada grupo se toman las primeras que sirvan; las descartadas y el motivo se anotan en la lista.
La semilla elige el sorteo: 2026 para comidas_nuevas.md (España) y 2027 para comidas_3.md (varios países).
"""
import json
import random
import sys
import time
import urllib.parse
import urllib.request

SORTEOS = {2026: {
    "carne y guisos": (5, ["Asados de España", "Cocidos de España", "Platos de pollo de España", "Sopas y estofados de España"]),
    "pescado y marisco": (4, ["Platos de pescado de España", "Platos de marisco de España"]),
    "arroz y pasta": (2, ["Platos de arroz de España", "Pastas de España"]),
    "verdura, legumbre y huevo": (3, ["Ensaladas de España", "Platos de legumbre de España", "Platos de huevo de España"]),
    "queso y embutido": (3, ["Quesos de España", "Embutidos de España"]),
    "dulces": (3, ["Postres y dulces de España"]),
}, 2027: {
    "carne y aves": (6, ["Platos de cerdo", "Platos de ternera", "Platos de pollo", "Platos de cordero", "Platos de carne de Argentina"]),
    "cocina mexicana": (4, ["Antojitos mexicanos", "Tacos", "Sopas de México", "Platos de cerdo de México"]),
    "pescado y marisco": (4, ["Platos de pescado", "Platos de marisco"]),
    "arroz y pasta": (2, ["Platos de arroz", "Platos de pasta"]),
    "verdura, ensalada y huevo": (2, ["Platos de verdura", "Ensaladas", "Platos de huevo"]),
    "dulces": (2, ["Postres"]),
}}


def paginas(categoria):
    url = "https://es.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "list": "categorymembers", "cmlimit": 500, "cmtype": "page",
        "cmtitle": "Categoría:" + categoria})
    time.sleep(5)       # Wikipedia limita el ritmo
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "practica-rai/1.0"}), timeout=30) as r:
        return [p["title"] for p in json.load(r)["query"]["categorymembers"]]


semilla = int((sys.argv[1:] or [2026])[0])
sorteo = random.Random(semilla)
for grupo, (cuantas, categorias) in SORTEOS[semilla].items():
    titulos = sorted({t for c in categorias for t in paginas(c)})
    print(f"{grupo} ({cuantas} de {len(titulos)}):", "; ".join(sorteo.sample(titulos, min(len(titulos), cuantas * 4))))
