"""Página web del buscador. Uso: python web.py, y abrir http://localhost:8000"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlsplit

from elasticsearch import Elasticsearch

from buscar import Buscador

PAGINA = Path(__file__).with_name("web.html")
FONDO = Path(__file__).with_name("fondo.svg")
CAMPOS = ("bebida", "tipo", "pais", "nombre", "comida", "cuerpo", "acidez", "desde", "hasta")
RESPUESTAS = ["carne", "aves", "caza", "pescado", "marisco", "pasta", "verdura", "queso", "embutido", "dulce"]
INGREDIENTE = {"aves": "pollo", "caza": "ciervo", "carne": "ternera", "dulce": "postre"}    # como los llama la tabla
# platos que dependen del relleno: si no se dice, se pregunta
SIN_RELLENO = {f"{p}{s}" for p in ("taco", "burrito", "enchilada", "fajita", "quesadilla", "empanada", "croqueta") for s in ("", "s")}
RELLENOS = ["carne", "cerdo", "pollo", "pescado", "marisco", "verdura"]
CERROJO = Lock()


class BuscadorWeb(Buscador):
    cambios = {}        # lo que el usuario corrige a mano; el cerrojo evita que se mezclen dos búsquedas

    def interpretar(self, frase):
        return super().interpretar(frase) | self.cambios


def leer_cambios(campos):
    """Pasa los campos de la página al formato del buscador. Un campo vacío quita ese filtro."""
    e = {c: campos[c].strip() or None for c in ("bebida", "tipo", "pais", "nombre", "comida")}
    e |= {c: campos[c].split("|") if campos[c] else None for c in ("cuerpo", "acidez")}
    desde, hasta = campos["desde"] or campos["hasta"], campos["hasta"] or campos["desde"]
    return e | {"anios": (int(desde), int(hasta)) if desde else None}


def responder(b, frase, cambios=None, ingrediente=None, adivinar=False):
    b.cambios = cambios or {}
    e = b.interpretar(frase)
    if not any(e.values()):       # al abrir la página
        return {"campos": e, "inicio": True, "vinos": b.vinos(e, 10), "cervezas": b.cervezas(e, 10)}
    relleno = e["comida"] in SIN_RELLENO
    if relleno and ingrediente:
        b.cambios = b.cambios | {"comida": f"{e['comida']} {INGREDIENTE.get(ingrediente, ingrediente)}"}
        r = b.buscar(frase)
        r.pop("por_nombre", None)
        return {"campos": e, "relleno": ingrediente} | r
    if relleno and not adivinar:
        return {"campos": e, "pregunta": e["comida"], "relleno": True, "respuestas": RELLENOS}
    conocida = not e["comida"] or e["bebida"] == "cerveza" or b.alimentos(e["comida"]) or b.bastan_las_palabras(e["comida"])
    if conocida or adivinar:
        return {"campos": e} | b.buscar(frase)
    if ingrediente:
        b.cambios = b.cambios | {"comida": INGREDIENTE.get(ingrediente, ingrediente)}
        r = b.buscar(frase)
        r.pop("por_nombre", None)
        return {"campos": e, "ingrediente": ingrediente} | r
    r = {"campos": e, "pregunta": e["comida"], "respuestas": RESPUESTAS}
    otros = b.vinos(e | {"comida": None, "nombre": e["comida"]}, 10)       # quizá era una bodega, como «lopez»
    return r | ({"por_nombre": otros} if otros["total"] else {})


class Peticion(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
        if url.path == "/":
            self.enviar(200, "text/html", PAGINA.read_bytes())
        elif url.path == "/fondo.svg":
            self.enviar(200, "image/svg+xml", FONDO.read_bytes())
        elif url.path == "/paises":
            self.enviar(200, "application/json", json.dumps(sorted(set(buscador.paises.values()))).encode())
        elif url.path == "/buscar":
            try:
                cambios = leer_cambios(q) if all(c in q for c in CAMPOS) else None
            except ValueError:
                return self.enviar(400, "application/json", b'{"error": "El a\\u00f1o debe ser un n\\u00famero."}')
            with CERROJO:
                r = responder(buscador, q.get("q", "")[:200], cambios, q.get("ingrediente"), "adivinar" in q)
            self.enviar(200, "application/json", json.dumps(r, ensure_ascii=False).encode())
        else:
            self.enviar(404, "text/plain", b"No existe")

    def enviar(self, estado, tipo, cuerpo):
        self.send_response(estado)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    buscador = BuscadorWeb(Elasticsearch("http://127.0.0.1:9200"))
    print("Cargando el modelo...", flush=True)
    buscador.vector("asado")
    print("Listo: http://localhost:8000", flush=True)
    # con hilos: el navegador abre conexiones de reserva que bloquearían a un servidor de uno en uno
    ThreadingHTTPServer(("127.0.0.1", 8000), Peticion).serve_forever()
