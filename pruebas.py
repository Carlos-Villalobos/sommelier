"""Pruebas del buscador contra los índices reales. Uso: python pruebas.py"""
import re

from elasticsearch import Elasticsearch

from buscar import Buscador
from web import CAMPOS, RESPUESTAS, BuscadorWeb, leer_cambios, responder

b = Buscador(Elasticsearch("http://127.0.0.1:9200"))
CASOS = {
    "tinto argentino de 1998 para un asado":
        {"tipo": "Tinto", "pais": "Argentina", "anios": (1998, 1998), "comida": "asado"},
    "mejor vino de 1998 en Argentina": {"bebida": "vino", "pais": "Argentina", "anios": (1998, 1998)},
    "marisco": {"comida": "marisco"},
    "pescado blanco": {"comida": "pescado blanco"},
    "un blanco para pescado blanco": {"tipo": "Blanco", "comida": "pescado blanco"},
    "vino dulce para un postre": {"bebida": "vino", "tipo": "Dulce", "comida": "postre"},
    "comida mexicana": {"comida": "comida mexicana"},
    "para una paella, un blanco español": {"tipo": "Blanco", "pais": "España", "comida": "paella"},
    "rioja para cordero": {"nombre": "rioja", "comida": "cordero"},
    "malbec argentino": {"pais": "Argentina", "nombre": "malbec"},
    "vega sicilia": {"nombre": "vega sicilia"},
    "tintos españoles de los 90": {"tipo": "Tinto", "pais": "España", "anios": (1990, 1999)},
    "blanco de Nueva Zelanda de los 2000": {"tipo": "Blanco", "pais": "Nueva Zelanda", "anios": (2000, 2009)},
    "cerveza con chocolate": {"bebida": "cerveza", "comida": "chocolate"},
    "salmón": {"comida": "salmon"},
    "salmón a la plancha": {"comida": "salmon plancha"},
    "tinto argentino de 1890": {"tipo": "Tinto", "pais": "Argentina"},
    "": {},
    "macarrones con tomate": {"comida": "macarrones tomate"},
    "queso de cabra con miel": {"comida": "queso cabra miel"},
    "ceviche de corvina": {"comida": "ceviche corvina"},
    "rioja con cordero": {"nombre": "rioja", "comida": "cordero"},
    "tinto de toro": {"tipo": "Tinto", "nombre": "toro"},
    "tinto con queso": {"tipo": "Tinto", "comida": "queso"},
    "entrecot a la pimienta": {"comida": "entrecot"},
    "tinto con cuerpo": {"tipo": "Tinto", "cuerpo": ["Con cuerpo", "Con mucho cuerpo"]},
    "blanco ligero y poco ácido": {"tipo": "Blanco", "cuerpo": ["Muy ligero", "Ligero"], "acidez": ["Baja", "Media"]},
    "tinto con poco cuerpo para pasta": {"tipo": "Tinto", "cuerpo": ["Muy ligero", "Ligero"], "comida": "pasta"},
    "vino para un guiso ligero": {"bebida": "vino", "comida": "guiso ligero"},
    "cerveza con sabor a chocolate": {"bebida": "cerveza", "comida": "chocolate"},
}
fallos = 0
for frase, esperado in CASOS.items():
    obtenido = {k: v for k, v in b.interpretar(frase).items() if v}
    if obtenido != esperado:
        fallos += 1
        print(f"FALLO «{frase}»\n   esperado {esperado}\n   obtenido {obtenido}")


def comprobar(que, condicion):
    global fallos
    if not condicion:
        fallos += 1
        print("FALLO", que)


r = b.buscar("marisco")
comprobar("marisco: todos los vinos van con marisco",
          all(any("arisco" in p for p in v["platos"]) for v in r["vinos"]["lista"]))
comprobar("marisco: la bodega sale aparte", any("Marisco" in v["bodega"] for v in r["por_nombre"]["lista"]))
r = b.buscar("queso azul")
comprobar("queso azul: sin confundirlo con pescado azul", all("Queso azul" in v["platos"] for v in r["vinos"]["lista"]))
r = b.buscar("mejor vino de 1998 en Argentina")
comprobar("Argentina 1998: 56 vinos", r["vinos"]["total"] == 56)
comprobar("Argentina 1998: país, año y orden", all(v["pais"] == "Argentina" and v["anio"] == 1998 for v in r["vinos"]["lista"])
          and [v["nota"] for v in r["vinos"]["lista"]] == sorted((v["nota"] for v in r["vinos"]["lista"]), reverse=True))
comprobar("errata: malbek", any("Malbec" in v["uvas"] for v in b.buscar("malbek")["por_nombre"]["lista"]))
comprobar("lopez montchenot: sale por nombre", b.buscar("lopez montchenot")["por_nombre"]["lista"][0]["bodega"] == "López")
comprobar("mejor vino: los mejores de todos", b.buscar("mejor vino")["vinos"]["total"] > 100000)
comprobar("comida china: no vale coincidir en «comida»", b.buscar("comida china", modo="palabras")["vinos"]["total"] == 0)
comprobar("paella de marisco: sin ruido por nombre", "por_nombre" not in b.buscar("paella de marisco"))
comprobar("lopez: encuentra la bodega López", any(v["bodega"] == "López" for v in b.buscar("lopez")["por_nombre"]["lista"]))
r = b.buscar("tinto argentino con cuerpo para un asado")["vinos"]
comprobar("asado: hay tintos argentinos con cuerpo", len(r["lista"]) == 10 and all(
    v["tipo"] == "Tinto" and v["pais"] == "Argentina" and "cuerpo" in v["cuerpo"] for v in r["lista"]))
comprobar("asado: por palabras no encontraba nada",
          b.buscar("tinto argentino para un asado", modo="palabras")["vinos"]["total"] == 0)
r = b.buscar("salmón")["vinos"]
comprobar("salmón: pescado", all(any("escado" in p or "arisco" in p for p in v["platos"]) for v in r["lista"]))
comprobar("queso azul: con el plato exacto no entra el significado", "platos_parecidos" not in b.buscar("queso azul")["vinos"])
r = b.buscar("queso azul")["cervezas"]["lista"][:3]
comprobar("queso azul: cervezas en inglés", all("blue" in c["coincide"].lower() for c in r))
r = b.buscar("cerveza de 2015 con chocolate")["cervezas"]["lista"]
comprobar("cerveza de 2015: el año también filtra por significado", r and all(c["anio"] == 2015 for c in r))
comprobar("las tres primeras de cada modo existen", all(
    len(b.buscar("hamburguesa", 3, m)["cervezas"]["lista"]) == 3 for m in ("significado", "hibrido")))
comprobar("fuet: la tabla lo lleva al embutido", all("Embutido" in v["platos"] for v in b.buscar("fuet")["vinos"]["lista"]))
r = b.buscar("zurrukutuna")["vinos"]       # no está en la tabla: decide el modelo
comprobar("un plato desconocido pasa al significado", len(r["platos_parecidos"]) == 3 and len(r["lista"]) == 10)
primeras = lambda frase, n=3: [" ".join(c["platos"]).lower() for c in b.buscar(frase)["cervezas"]["lista"][:n]]
comprobar("tacos de carne: cervezas con carne", all(re.search("beef|steak|carne", p) for p in primeras("tacos de carne")))
comprobar("tacos de pescado: cervezas con pescado", all(re.search("fish|salmon", p) for p in primeras("tacos de pescado")))
comprobar("pavo: cervezas con pavo", all("turkey" in p for p in primeras("pavo relleno", 2)))
comprobar("solomillo de cerdo es cerdo", all("pork" in p or "bacon" in p for p in primeras("solomillo de cerdo")))
r = b.buscar("tacos de carne asada con pico de gallo")["vinos"]["lista"]
comprobar("pico de gallo no es un pescado", all("Ternera y vacuno" in v["platos"] for v in r))
comprobar("hamburguesa con queso también es carne", all("Ternera y vacuno" in v["platos"] for v in b.buscar("hamburguesa con queso")["vinos"]["lista"][:5]))
comprobar("hamburguesa vegetal no es carne", "Ternera y vacuno" not in str(b.consulta_comida("hamburguesa vegetal", "hibrido")))
comprobar("platos salados sin vinos dulces", all(v["tipo"] != "Dulce" for q in ("tacos", "sopa de cebolla") for v in b.buscar(q)["vinos"]["lista"]))
comprobar("el postre sí admite dulces, y el que lo pide también", all(
    any(v["tipo"] == "Dulce" for v in b.buscar(q)["vinos"]["lista"]) for q in ("tarta de queso", "queso azul", "vino dulce para tacos")))
comprobar("ribera del duero es una región", b.interpretar("ribera del duero")["nombre"] == "ribera duero")
w = BuscadorWeb(b.es)
w.modelo = b.modelo
r = responder(w, "zurrukutuna")
comprobar("web: ante un plato desconocido pregunta y no adivina", r["pregunta"] == "zurrukutuna" and "vinos" not in r)
comprobar("web: todas las respuestas llevan a vinos sin usar el modelo", all(
    r["vinos"]["lista"] and "platos_parecidos" not in r["vinos"]
    for r in (responder(w, "zurrukutuna", ingrediente=i) for i in RESPUESTAS)))
r = responder(w, "tinto para cordero", leer_cambios(dict.fromkeys(CAMPOS, "") | {"comida": "cordero", "tipo": "Rosado"}))
comprobar("web: la corrección manda sobre la frase", {v["tipo"] for v in r["vinos"]["lista"]} == {"Rosado"})
comprobar("web: las correcciones no pasan a la búsqueda siguiente", responder(w, "tinto para cordero")["campos"]["tipo"] == "Tinto")
r = responder(w, "tacos")
comprobar("web: tacos a secas pregunta de qué son", r["pregunta"] == "tacos" and "vinos" not in r)
r = responder(w, "tacos", ingrediente="carne")
comprobar("web: tacos de carne lleva a vinos y cervezas", r["vinos"]["lista"] and r["cervezas"]["lista"] and "pregunta" not in r)
comprobar("web: tacos, me da igual", "vinos" in responder(w, "tacos", adivinar=True))
r = responder(w, "")
notas = [v["nota"] for v in r["vinos"]["lista"]]
comprobar("web: al abrir salen los 10 vinos con mejor nota y 10 cervezas",
          len(notas) == len(r["cervezas"]["lista"]) == 10 and notas == sorted(notas, reverse=True))
print("todo correcto" if not fallos else f"{fallos} fallos", f"({len(CASOS) + 38} pruebas)")
raise SystemExit(bool(fallos))
