"""Crea los índices vinos, cervezas y platos. Si ya existen, los borra y los vuelve a crear.

Uso: python indexar.py            los tres (unos 4 minutos)
     python indexar.py platos     solo el que se indique
"""
import json
import sys
from pathlib import Path

import numpy as np
from elasticsearch import Elasticsearch, helpers

from vectorizar import DIMENSIONES, pasajes, platos_frecuentes, texto_plato

DATOS = Path(__file__).with_name("datos")
AJUSTES = {"number_of_shards": 1, "number_of_replicas": 0, "analysis": {
    "filter": {"vacias_es": {"type": "stop", "stopwords": "_spanish_"},
               "raiz_es": {"type": "stemmer", "language": "light_spanish"}},
    "analyzer": {
        # nombres propios: sin raíces, y «rutini» o «lopez» encuentran «Rutini» y «López»
        "nombres": {"tokenizer": "standard", "filter": ["lowercase", "asciifolding"]},
        "espanol": {"tokenizer": "standard", "filter": ["lowercase", "vacias_es", "raiz_es", "asciifolding"]}}}}

NOMBRE = {"type": "text", "analyzer": "nombres"}
FILTRO = {"type": "keyword"}                                    # para filtrar y contar
FILTRO_NOMBRE = {"type": "keyword", "fields": {"texto": NOMBRE}}  # y además para buscar
INGLES = {"type": "text", "analyzer": "english"}
# flat: compara con todos los vectores; son menos de 2000 y así el resultado es exacto
VECTOR = {"type": "dense_vector", "dims": DIMENSIONES, "similarity": "cosine", "index_options": {"type": "flat"}}

MAPPINGS = {
    "vinos": {
        "id": {"type": "integer"}, "nombre": NOMBRE, "bodega": FILTRO_NOMBRE, "region": FILTRO_NOMBRE,
        "uvas": FILTRO_NOMBRE, "tipo": FILTRO, "cuerpo": FILTRO, "acidez": FILTRO, "pais": FILTRO,
        "platos": {"type": "keyword", "fields": {"texto": {"type": "text", "analyzer": "espanol"}}},
        "abv": {"type": "float"}, "votos": {"type": "integer"}, "media": {"type": "float"}, "nota": {"type": "float"},
        # nested: cada añada conserva juntos su año, sus votos y su nota
        "anadas": {"type": "nested", "properties": {
            "anio": {"type": "short"}, "votos": {"type": "integer"}, "media": {"type": "float"},
            "nota": {"type": "float"}, "dudosa": {"type": "boolean"}}}},
    "cervezas": {
        "id": {"type": "integer"}, "nombre": NOMBRE, "lema": INGLES, "descripcion": INGLES, "platos": INGLES,
        "consejos": INGLES, "abv": {"type": "float"}, "ibu": {"type": "float"}, "ebc": {"type": "float"},
        "anio": {"type": "short"}, "maltas": FILTRO_NOMBRE, "lupulos": FILTRO_NOMBRE,
        "pasajes": {"type": "nested", "properties": {"parte": FILTRO, "texto": {"type": "text", "index": False},
                                                     "vector": VECTOR}}},
    "platos": {"plato": FILTRO, "vinos": {"type": "integer"}, "vector": VECTOR},
}


def documentos(indice):
    """Pares (id, documento) de cada índice."""
    if indice != "vinos":
        z = np.load(DATOS / "vectores.npz")
        vector = dict(zip(z["textos"].tolist(), z["vectores"].tolist()))
    if indice == "platos":
        for plato, vinos in platos_frecuentes().items():
            yield plato, {"plato": plato, "vinos": vinos, "vector": vector[texto_plato(plato)]}
        return
    with (DATOS / f"{indice}.jsonl").open(encoding="utf-8") as f:
        for d in map(json.loads, f):
            if indice == "cervezas":
                d["pasajes"] = [{"parte": parte, "texto": t, "vector": vector[t]} for parte, t in pasajes(d)]
            yield d["id"], d


if __name__ == "__main__":
    es = Elasticsearch("http://127.0.0.1:9200", request_timeout=120)
    for indice in sys.argv[1:] or MAPPINGS:
        campos = MAPPINGS[indice]
        es.indices.delete(index=indice, ignore_unavailable=True)
        es.indices.create(index=indice, settings=AJUSTES, mappings={"dynamic": "strict", "properties": campos})
        enviados, _ = helpers.bulk(es, ({"_index": indice, "_id": i, "_source": d} for i, d in documentos(indice)),
                                   refresh="wait_for")
        total = es.count(index=indice)["count"]
        assert total == enviados > 0, f"{indice}: enviados {enviados}, indexados {total}"
        print(total, "en el índice", indice)
