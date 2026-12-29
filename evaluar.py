"""Mide los tres modos, las dos versiones anteriores del buscador («inicial» y «segunda») y el azar.

Uso: python evaluar.py                    con evaluacion/comidas.md
     python evaluar.py comidas_nuevas     con otra lista de esa carpeta

Guarda los resultados en evaluacion/resultados_<lista>.json. «frase» pasa por todo el buscador; «comida» recibe la comida ya
separada, y así se ve qué fallos son de interpretación y cuáles de búsqueda.
"""
import functools
import json
import random
import re
import sys
from pathlib import Path

from elasticsearch import Elasticsearch

from buscar import RELLENO, Buscador, normalizar
from evaluacion.buscar_v1 import Buscador as BuscadorInicial
from evaluacion.buscar_v2 import Buscador as BuscadorSegundo
from vectorizar import leer

CARPETA = Path(__file__).with_name("evaluacion")
MODOS = ("palabras", "significado", "hibrido", "inicial", "segunda")      # las dos últimas son el híbrido antes de cada corrección
N = 10


def leer_comidas(lista="comidas"):
    filas = [[c.strip() for c in linea.strip().strip("|").split("|")]
             for linea in (CARPETA / f"{lista}.md").read_text(encoding="utf-8").splitlines() if re.match(r"\| \d+ \|", linea)]
    partir = lambda celda: [x.strip() for x in celda.split(",")]
    return [{"comida": f[1], "grupo": f[2], "platos": set(partir(f[3])), "tipos": set(partir(f[4])),
             "palabras": re.compile(r"\b(?:" + "|".join(map(re.escape, partir(f[5]))) + ")", re.I)} for f in filas]


def acierta(bebida, d, c):
    if bebida == "vinos":
        return d["tipo"] in c["tipos"] and bool(c["platos"] & set(d["platos"]))
    return any(c["palabras"].search(p) for p in d["platos"])


def medir(aciertos):
    """P@10 divide siempre entre 10: una lista corta o vacía cuenta como fallo."""
    primero = next((i for i, a in enumerate(aciertos, 1) if a), None)
    return {"P@10": sum(aciertos) / N, "P@1": float(bool(aciertos and aciertos[0])), "MRR": 1 / primero if primero else 0}


def azar(p):
    return {"P@10": p, "P@1": p, "MRR": sum(p * (1 - p) ** (k - 1) / k for k in range(1, N + 1))}


def media(valores):
    valores = list(valores)
    return sum(valores) / len(valores)


def intervalo(diferencias, veces=10000):
    """Intervalo del 95 % de la diferencia media, volviendo a sortear las comidas (bootstrap)."""
    r = random.Random(0)
    m = sorted(media(r.choices(diferencias, k=len(diferencias))) for _ in range(veces))
    return m[int(veces * .025)], m[int(veces * .975)]


if __name__ == "__main__":
    lista = (sys.argv[1:] or ["comidas"])[0]
    comidas = leer_comidas(lista)
    assert comidas, f"{lista}.md no tiene comidas"
    assert medir([False, True]) == {"P@10": .1, "P@1": 0, "MRR": .5} and medir([])["MRR"] == 0
    todo = {"vinos": leer("vinos.jsonl"), "cervezas": leer("cervezas.jsonl")}
    es = Elasticsearch("http://127.0.0.1:9200")
    nuevo, anteriores = Buscador(es), {"inicial": BuscadorInicial(es), "segunda": BuscadorSegundo(es)}
    nuevo.vector = anteriores["inicial"].vector = anteriores["segunda"].vector = functools.lru_cache(None)(nuevo.vector)      # cada comida se codifica una vez, no una por modo
    filas = []
    for c in comidas:
        for bebida, docs in todo.items():
            filas.append({"comida": c["comida"], "grupo": c["grupo"], "bebida": bebida, "entrada": "azar", "modo": "azar",
                          **azar(media(acierta(bebida, d, c) for d in docs))})
        separada = dict.fromkeys(("bebida", "tipo", "pais", "anios", "nombre", "cuerpo", "acidez")) | {
            "comida": " ".join(p for p in normalizar(c["comida"]).split() if p not in RELLENO)}
        for nombre in MODOS:
            b, modo = (anteriores[nombre], "hibrido") if nombre in anteriores else (nuevo, nombre)
            r = b.buscar(c["comida"], N, modo)
            for entrada, salida in (("frase", r), ("comida", {"vinos": b.vinos(separada, N, modo),
                                                              "cervezas": b.cervezas(separada, N, modo)})):
                for bebida in todo:
                    s = salida.get(bebida, {"lista": []})
                    ok = [acierta(bebida, d, c) for d in s["lista"]]
                    filas.append({"comida": c["comida"], "grupo": c["grupo"], "bebida": bebida, "entrada": entrada,
                                  "modo": nombre, **medir(ok), "vacia": not ok, "entendido": r["entendido"],
                                  "parecidos": s.get("platos_parecidos"),
                                  "lista": [[d["nombre"], d.get("tipo", d.get("coincide")), a]
                                            for d, a in zip(s["lista"], ok)]})
    (CARPETA / f"resultados_{lista}.json").write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")

    for bebida in todo:
        for entrada in ("frase", "comida"):
            print(f"\n{bebida}, entrada: {entrada}")
            por = {}
            for modo in ("azar",) + MODOS:
                f = por[modo] = [x for x in filas if x["bebida"] == bebida and x["modo"] == modo and x["entrada"] in (entrada, "azar")]
                print(f"  {modo:12}", *(f"{m} {media(x[m] for x in f):.3f}" for m in ("P@10", "P@1", "MRR")),
                      f"vacías {sum(x.get('vacia', False) for x in f)}")
            for x, y in (("significado", "palabras"), ("hibrido", "palabras"), ("hibrido", "significado"), ("hibrido", "azar"), ("hibrido", "inicial"), ("hibrido", "segunda")):
                d = [p["P@10"] - q["P@10"] for p, q in zip(por[x], por[y])]
                print(f"  P@10 {x} - {y}: {media(d):+.3f}, intervalo {intervalo(d)[0]:+.3f} a {intervalo(d)[1]:+.3f}")
