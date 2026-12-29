"""Convierte en vectores los platos y las cervezas, y los guarda en datos/vectores.npz. Uso: python vectorizar.py

Los vinos no necesitan vector propio: sus platos son pocas categorías que se repiten. Se busca qué categorías se
parecen a la comida y luego los vinos que las llevan.
"""
import fcntl
import json
from collections import Counter
from pathlib import Path

import numpy as np

from preparar import PLATOS

DATOS = Path(__file__).with_name("datos")
MODELO = "Qwen/Qwen3-Embedding-0.6B"
DIMENSIONES = 1024
MINIMO_VINOS = 100   # las categorías con menos vinos (patatas fritas, 2) se parecen a todo y apenas recomiendan nada
TAREA = "Instruct: Given a dish in Spanish, retrieve the type of food it is or its main ingredient\nQuery: "
TAREA_CERVEZA = ("Instruct: Given a dish or ingredient in Spanish, retrieve the same dish or ingredient in English\n"
                 "Query: ")     # las cervezas nombran platos concretos, no categorías


class Modelo:
    def __init__(self):
        # el modelo ocupa más de 2 GB: dos copias a la vez agotan la memoria y tiran la máquina
        self.turno = open("/tmp/sumiller.lock", "w")
        try:
            fcntl.flock(self.turno, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Otro programa del Sumiller ya usa el modelo. Ciérralo (Ctrl+C en web.py) y repite.") from None
        from sentence_transformers import SentenceTransformer  # tarda en cargar: solo cuando hace falta
        import torch
        self.red = SentenceTransformer(MODELO, device="cpu", model_kwargs={"dtype": torch.float32})

    def documentos(self, textos):
        return self.red.encode(textos, normalize_embeddings=True, batch_size=32)

    def consulta(self, texto, tarea=TAREA):
        return self.red.encode(tarea + texto, normalize_embeddings=True).tolist()


def leer(nombre):
    with (DATOS / nombre).open(encoding="utf-8") as f:
        return [json.loads(linea) for linea in f]


def texto_plato(plato):
    """Nombre en español y en inglés: el modelo acierta más con los dos."""
    return f"{plato} ({next(en for en, es in PLATOS.items() if es == plato)})"


def pasajes(cerveza):
    """Cada plato va aparte, y el sabor también: así se sabe qué parte de la ficha ha coincidido."""
    return [("plato", p) for p in cerveza["platos"]] + [("sabor", f"{cerveza['lema']} {cerveza['descripcion']}")]


def platos_frecuentes():
    veces = Counter(p for v in leer("vinos.jsonl") for p in v["platos"])
    return {p: n for p, n in veces.items() if n >= MINIMO_VINOS}


if __name__ == "__main__":
    textos = {texto_plato(p) for p in platos_frecuentes()} | {t for c in leer("cervezas.jsonl") for _, t in pasajes(c)}
    textos = sorted(textos, key=len)        # textos de largo parecido juntos: se codifican antes
    vectores = Modelo().documentos(textos)
    assert vectores.shape == (len(textos), DIMENSIONES)
    np.savez_compressed(DATOS / "vectores.npz", textos=np.array(textos), vectores=vectores.astype("float32"))
    print(len(textos), "vectores en vectores.npz")
