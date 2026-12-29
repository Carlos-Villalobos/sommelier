"""Buscador de vinos y cervezas. Uso: python buscar.py "tinto argentino con cuerpo para un asado"

Separa la frase en tipo, país, años, cuerpo, acidez, nombre y comida. La comida se busca solo en los platos: así «marisco» no devuelve
la bodega Marisco Vineyards. Si la palabra también es un nombre, esos vinos van en una lista aparte.

La comida se puede buscar de tres modos: «palabras», «significado» (vectores) o «hibrido», que es el normal: mira la
tabla de alimentos.py, después las palabras y al final el significado.
"""
import re
import sys
import unicodedata

from elasticsearch import Elasticsearch

from alimentos import CARNES_Y_PESCADOS, CORTES, INGREDIENTES, POR_DEFECTO, leer_tabla
from vectorizar import TAREA, TAREA_CERVEZA, Modelo

TIPOS = {"tintos?": "Tinto", "blancos?": "Blanco", "rosados?": "Rosado", "espumosos?": "Espumoso",
         "dulces?": "Dulce", "generosos?": "Generoso"}
# van en orden: «poco cuerpo» se mira antes que «cuerpo»
CUERPO = {r"(?:con )?much(?:o|isimo) cuerpo": ["Con mucho cuerpo"], r"(?:con |de )?cuerpo medio|medio cuerpo": ["Medio"],
          r"(?:con |de )?poco cuerpo|muy ligeros?|ligeros?": ["Muy ligero", "Ligero"],
          r"con cuerpo|robustos?|potentes?|corpulentos?": ["Con cuerpo", "Con mucho cuerpo"]}
# cuatro de cada cinco vinos tienen la acidez alta, así que «poco ácido» es todo lo demás
ACIDEZ = {r"(?:poco|nada) acidos?|(?:con )?(?:acidez baja|baja acidez|poca acidez)": ["Baja", "Media"],
          r"(?:con )?(?:acidez media|media acidez)": ["Media"],
          r"(?:muy )?acidos?|(?:con )?(?:acidez alta|alta acidez|mucha acidez)": ["Alta"]}
GENTILICIOS = {  # los demás países se reconocen por su nombre
    r"argentin[oa]s?": "Argentina", r"espanol(?:a|es|as)?": "España", r"frances(?:a|es|as)?": "Francia",
    r"italian[oa]s?": "Italia", r"chilen[oa]s?": "Chile", r"mexican[oa]s?": "México",
    r"portugues(?:a|es|as)?": "Portugal", r"aleman(?:a|es|as)?": "Alemania", r"austriac[oa]s?": "Austria",
    r"australian[oa]s?": "Australia", r"sudafrican[oa]s?": "Sudáfrica", r"uruguay[oa]s?": "Uruguay",
    r"brasilen[oa]s?": "Brasil", r"estadounidenses?|american[oa]s?": "Estados Unidos", r"grieg[oa]s?": "Grecia",
    r"hungar[oa]s?": "Hungría", r"suiz[oa]s?": "Suiza", r"canadienses?": "Canadá",
    r"neozeland[eé]s(?:a|es|as)?": "Nueva Zelanda", r"georgian[oa]s?": "Georgia", r"peruan[oa]s?": "Perú"}
# palabras que no dicen nada sobre la comida ni el nombre
RELLENO = set("""a al algo algun alguna ano anos beber bebida bien botella buen buena buenas bueno buenos busco cena
    cenar cerveza cervezas comer cual cuales dame de del el en es esta este hacer hago hoy la las lo los me mejor mejores
    mi noche para con pimienta por que quiero recomienda recomiendame sabor se son tomar top un una unas unos va van vino vinos voy y
    acompanar 10""".split())
# tras estas palabras, «blanco», «dulce» o «griega» describen la comida, no el vino
COMIDAS = set("comida cocina plato platos arroz ajo chocolate salsa ensalada tortilla pan crema sopa pulpo "
              "guiso caldo estofado cena".split())

NOMBRES = ["nombre", "bodega.texto", "uvas.texto", "region.texto"]
CON_DULCE = re.compile("postre|fruta|dulce|tarta|pastel|chocolate|azul")      # comidas que admiten un vino dulce
PESOS = (1, .5, .25)        # platos que se toman al buscar por significado: el más parecido manda
CERVEZA = ["nombre^2", "lema", "descripcion^2", "platos^2", "maltas.texto", "lupulos.texto"]


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


class Buscador:
    def __init__(self, es):
        self.es = es
        self.modelo = None
        campos = {"pais": 100, "platos": 200, "uvas": 2000, "region": 5000, "bodega": 50000}
        r = es.search(index="vinos", size=0, aggs={c: {"terms": {"field": c, "size": n}} for c, n in campos.items()})
        valores = {c: [b["key"] for b in r["aggregations"][c]["buckets"]] for c in campos}
        self.paises = {re.escape(normalizar(p)): p for p in valores["pais"]} | GENTILICIOS
        self.platos = {tuple(self.raices(p)): p for p in valores["platos"]}
        self.tablas, self.tablas_cerveza = [
            [{tuple(self.raices(a)): c for a, c in leer_tabla(t)} for t in tablas]
            for tablas in ((INGREDIENTES, POR_DEFECTO), (CARNES_Y_PESCADOS, CORTES))]
        self.genericas = set(self.raices("comida plato"))      # no distinguen: «comida china» no es «comida picante»
        self.raices_platos = {r for p in self.platos for r in p} - self.genericas
        self.palabras_platos = {w for p in valores["platos"] for w in normalizar(p).split()}
        self.origenes = {normalizar(v) for c in ("uvas", "region") for v in valores[c]}
        # la frase llega sin preposiciones: «ribera del duero» es «ribera duero»
        cortos = {" ".join(p for p in o.split() if p not in RELLENO) for o in self.origenes}
        self.origenes |= {o for o in cortos if " " in o}
        self.bodegas = {normalizar(v) for v in valores["bodega"]}

    def raices(self, texto):
        return [t["token"] for t in self.es.indices.analyze(index="vinos", analyzer="espanol", text=texto)["tokens"]]

    def interpretar(self, frase):
        texto = " ".join(re.sub(r"[^\w,]+", " ", normalizar(frase)).replace(",", " , ").split())
        e = {"bebida": None, "tipo": None, "pais": None, "anios": None, "nombre": None, "comida": None,
             "cuerpo": None, "acidez": None}
        vino, cerveza = re.search(r"\bvinos?\b", texto), re.search(r"\bcervezas?\b", texto)
        if bool(vino) != bool(cerveza):
            e["bebida"] = "vino" if vino else "cerveza"

        def quitar(m):
            nonlocal texto
            texto = texto[:m.start()] + " , " + texto[m.end():]

        if m := re.search(r"\b(?:anos|decada de los|de los|los)\s+(?:19|20)?(\d)0s?\b", texto):
            siglo = 2000 if int(m[1]) <= 2 else 1900
            e["anios"] = (siglo + int(m[1]) * 10, siglo + int(m[1]) * 10 + 9)
            quitar(m)
        elif m := re.search(r"\b(19[5-9]\d|20[0-2]\d)\b", texto):
            e["anios"] = (int(m[1]), int(m[1]))
            quitar(m)

        def describe_vino(m):
            """¿«blanco» o «argentino» habla del vino, y no de la comida, como en «pescado blanco»?"""
            antes = texto[:m.start()].split()
            if not antes or antes[-1] == "," or antes[-1] in RELLENO:
                return True
            tras_para = re.search(r"\b(?:para|con)\b", texto[:m.start()])
            return not tras_para and antes[-1] not in COMIDAS | self.palabras_platos

        for clave, opciones in (("tipo", TIPOS), ("pais", self.paises), ("cuerpo", CUERPO), ("acidez", ACIDEZ)):
            for patron, valor in opciones.items():
                m = next((m for m in re.finditer(rf"\b(?:{patron})\b", texto) 
                          if describe_vino(m) or "cuerpo" in m[0] or "acidez" in m[0]), None)
                if m:
                    e[clave] = valor
                    quitar(m)
                    break

        def util(trozo):
            return " ".join(p for p in trozo.split() if p != "," and not p.isdigit() and p not in RELLENO) or None

        antes, separador, despues = (re.split(r"\b(para|con)\b", texto, maxsplit=1) + [None, None])[:3]
        # «rioja con cordero» nombra un vino; «macarrones con tomate» es todo comida
        if separador == "con" and util(antes) and not self.es_vino(util(antes)):
            e["comida"] = util(texto)
        elif separador and util(despues):
            e["nombre"], e["comida"] = util(antes), util(despues)
        elif resto := util(texto):
            e["nombre" if self.es_vino(resto) else "comida"] = resto
        return e

    def es_vino(self, texto):
        es_plato = self.raices_platos & set(self.raices(texto)) or self.alimentos(texto)
        return not es_plato and self.es_nombre(texto)

    def es_nombre(self, texto):
        """¿Contiene el nombre de una uva o una región, o es el nombre completo de una bodega?

        Una palabra suelta que solo es una bodega no basta: hay una que se llama Salmon.
        """
        p = texto.split()
        trozos = {" ".join(p[i:j]) for i in range(len(p)) for j in range(i + 1, len(p) + 1)}
        return bool(trozos & self.origenes) or len(p) > 1 and texto in self.bodegas

    def vector(self, texto, tarea=TAREA):
        if self.modelo is None:
            self.modelo = Modelo()
        return self.modelo.consulta(texto, tarea)

    def por_significado(self, comida):
        """Busca los platos más parecidos. Cada vino puntúa por el mejor que lleve, y no por cuántos reúna."""
        r = self.es.search(index="platos", size=len(PESOS), source=["plato"], knn={
            "field": "vector", "query_vector": self.vector(comida), "k": len(PESOS), "num_candidates": 50})
        platos = [h["_source"]["plato"] for h in r["hits"]["hits"]]
        return platos, self.mejor_de(platos, PESOS)

    @staticmethod
    def mejor_de(platos, pesos):
        return {"dis_max": {"queries": [
            {"constant_score": {"filter": {"term": {"platos": p}}, "boost": w}} for p, w in zip(platos, pesos)]}}

    def alimentos(self, comida, tablas=None):
        """Categorías de cada alimento de la tabla que nombra la comida, probando antes los nombres más largos."""
        for tabla in tablas or self.tablas:
            raices, partes = self.raices(comida), []
            for alimento in sorted(tabla, key=len, reverse=True):
                for i in range(len(raices) - len(alimento) + 1):
                    if tuple(raices[i:i + len(alimento)]) == alimento:
                        partes.append(tabla[alimento])
                        raices[i:i + len(alimento)] = [None] * len(alimento)
                        break
            if partes:
                return partes
        return []

    def bastan_las_palabras(self, comida):
        """¿Nombra la comida algún plato de los frecuentes, como «queso azul» o «chuletón de ternera»?"""
        r = self.es.search(index="vinos", size=0, query=self.por_comida(comida), track_total_hits=100)
        return r["hits"]["total"]["value"] >= 100

    def consulta_comida(self, comida, modo):
        """Devuelve los platos usados y la consulta. «hibrido» mira la tabla, después las palabras y al final el significado."""
        if modo == "hibrido" and (partes := self.alimentos(comida)):
            animal, corte = (self.alimentos(comida, [t]) for t in self.tablas_cerveza)
            if corte and not animal and ["Comida vegetariana"] not in partes and not any("Ternera y vacuno" in p for p in partes):
                partes.append(["Ternera y vacuno"])     # «hamburguesa con queso» también es carne
            return None, {"bool": {"minimum_should_match": 1, "should": [self.mejor_de(p, [1] * len(p)) for p in partes]}}
        if modo == "palabras" or modo == "hibrido" and self.bastan_las_palabras(comida):
            return None, self.por_comida(comida)
        return self.por_significado(comida)

    def por_comida(self, comida):
        """Los platos conocidos («queso azul») se buscan enteros; el resto, palabra a palabra."""
        raices, partes = self.raices(comida), []
        for plato in sorted(self.platos, key=len, reverse=True):
            for i in range(len(raices) - len(plato) + 1):
                if tuple(raices[i:i + len(plato)]) == plato:
                    partes.append({"match_phrase": {"platos.texto": self.platos[plato]}})
                    raices[i:i + len(plato)] = [None] * len(plato)
                    break
        partes += [{"term": {"platos.texto": r}} for r in raices if r and r not in self.genericas]
        if not partes:
            return {"match_none": {}}
        return {"bool": {"should": partes, "minimum_should_match": 1}}

    @staticmethod
    def por_nombre(nombre, erratas=False):
        if erratas:
            return {"multi_match": {"query": nombre, "fields": NOMBRES, "fuzziness": "AUTO", "prefix_length": 2}}
        return {"multi_match": {"query": nombre, "fields": NOMBRES, "type": "cross_fields", "operator": "and"}}

    def vinos(self, e, n, modo="hibrido", erratas=False, corregir=True):
        filtros = [{"term": {c: e[c]}} for c in ("tipo", "pais") if e[c]]
        filtros += [{"terms": {c: e[c]}} for c in ("cuerpo", "acidez") if e[c]]
        if e["nombre"]:
            filtros.append(self.por_nombre(e["nombre"], erratas))
        platos, comida = self.consulta_comida(e["comida"], modo) if e["comida"] else (None, None)
        if comida and modo == "hibrido" and not e["tipo"]:
            nombres = platos or [c for p in self.alimentos(e["comida"]) for c in p] or [e["comida"]]
            if not CON_DULCE.search(normalizar(" ".join(nombres))):
                filtros.append({"bool": {"must_not": {"term": {"tipo": "Dulce"}}}})
        if e["anios"]:          # manda la nota de esas añadas, sin contar las dudosas
            anada = {"bool": {"filter": [{"range": {"anadas.anio": {"gte": e["anios"][0], "lte": e["anios"][1]}}},
                                         {"term": {"anadas.dudosa": False}}]}}
            filtros.append({"nested": {"path": "anadas", "query": anada, "inner_hits": {
                "size": 1, "sort": [{"anadas.nota": "desc"}]}}})
            orden = [{"anadas.nota": {"order": "desc", "mode": "max", "nested": {"path": "anadas", "filter": anada}}}]
            consulta = {"bool": {"filter": filtros + ([comida] if comida else [])}}
        elif comida:            # manda el maridaje y la nota ajusta
            orden = ["_score", {"nota": "desc"}]
            # shortcut: el peso de la nota (al cuadrado) es provisional, fijarlo con la evaluación
            consulta = {"function_score": {
                "query": {"bool": {"must": comida, "filter": filtros}},
                "field_value_factor": {"field": "nota", "modifier": "square"}}}
        else:
            orden = [{"nota": "desc"}]
            consulta = {"bool": {"filter": filtros}}
        r = self.es.search(index="vinos", query=consulta, sort=orden, size=n, track_total_hits=True)
        if e["nombre"] and corregir and not erratas and not r["hits"]["total"]["value"]:
            return self.vinos(e, n, modo, erratas=True)
        lista = []
        for h in r["hits"]["hits"]:
            v = {k: x for k, x in h["_source"].items() if k != "anadas"}
            if e["anios"]:
                v |= h["inner_hits"]["anadas"]["hits"]["hits"][0]["_source"]
            lista.append(v)
        return {"total": r["hits"]["total"]["value"], "lista": lista} | ({"platos_parecidos": platos} if platos else {})

    def cervezas(self, e, n, modo="hibrido"):
        """De tipo, país y años, a las cervezas solo se les aplican los años, y solo si se piden cervezas."""
        texto = " ".join(filter(None, (e["nombre"] if e["bebida"] else None, e["comida"])))
        filtro = [{"range": {"anio": {"gte": e["anios"][0], "lte": e["anios"][1]}}}] if e["anios"] and e["bebida"] else []
        comun = {"index": "cervezas", "source_excludes": ["pasajes"], "track_total_hits": True}
        # si la comida nombra una carne o un pescado, van antes las que lo llevan: «tacos de carne» no son «fish tacos»
        partes = self.alimentos(e["comida"], self.tablas_cerveza) if modo == "hibrido" and e["comida"] else []
        cuantas = 500 if partes else max(n, 50)     # todas, para no dejar fuera a ninguna que lo lleve
        listas = []
        if modo != "significado" or not texto:
            consulta = {"bool": {"filter": filtro, "must": [
                {"multi_match": {"query": texto, "fields": CERVEZA}} if texto else {"match_all": {}}]}}
            listas.append(self.es.search(query=consulta, size=cuantas, **comun)["hits"])
        if modo != "palabras" and texto:
            listas.append(self.es.search(size=cuantas, knn={
                "field": "pasajes.vector", "query_vector": self.vector(texto, TAREA_CERVEZA), "k": cuantas, "num_candidates": 2000,
                "filter": filtro, "inner_hits": {"size": 1, "_source": ["pasajes.texto", "pasajes.parte"]}}, **comun)["hits"])
        # fusión por posición (RRF): suma 1 / (60 + puesto) de cada lista. La de Elasticsearch exige licencia de pago
        puntos, fichas = {}, {}
        for lista in listas:
            for puesto, h in enumerate(lista["hits"], 1):
                puntos[h["_id"]] = puntos.get(h["_id"], 0) + 1 / (60 + puesto)
                ficha = fichas.setdefault(h["_id"], dict(h["_source"]))
                if "inner_hits" in h:
                    p = h["inner_hits"]["pasajes"]["hits"]["hits"][0]["_source"]
                    ficha["coincide"] = p["texto"] if p["parte"] == "plato" else "su sabor"
        patrones = [re.compile(rf"\b(?:{'|'.join(p)})(?:s|es)?\b", re.I) for p in partes]
        orden = sorted(puntos, reverse=True, key=lambda i: (
            sum(any(p.search(plato) for plato in fichas[i]["platos"]) for p in patrones), puntos[i]))
        # por significado todas se parecen algo: solo se cuentan las que coinciden por palabras
        total = listas[0]["total"]["value"] if modo != "significado" or not texto else len(orden)
        return {"total": total, "lista": [fichas[i] for i in orden[:n]]}

    def buscar(self, frase, n=10, modo="hibrido"):
        e = self.interpretar(frase)
        r = {"entendido": {k: v for k, v in e.items() if v}}
        if e["bebida"] != "cerveza" and any(e.values()):
            r["vinos"] = self.vinos(e, n, modo)
        if e["bebida"] == "cerveza" or (e["bebida"] is None and e["comida"]):
            r["cervezas"] = self.cervezas(e, n, modo)
        if e["bebida"] != "cerveza" and e["comida"] and not re.search(r"\b(para|con)\b", normalizar(frase)):
            hay = r["vinos"]["total"] > 0 and "platos_parecidos" not in r["vinos"]
            otros = self.vinos(e | {"comida": None, "nombre": e["comida"]}, 3 if hay else n, corregir=not hay)
            if otros["total"]:
                r["por_nombre"] = otros
        return r


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    r = Buscador(Elasticsearch("http://127.0.0.1:9200")).buscar(" ".join(sys.argv[1:]))
    print("Entendido:", r.pop("entendido"))
    for titulo, clave in (("VINOS", "vinos"), ("CERVEZAS", "cervezas"), ("VINOS CON ESE NOMBRE", "por_nombre")):
        if clave not in r:
            continue
        parecidos = r[clave].get("platos_parecidos")
        if clave == "cervezas":
            print(f"\n{titulo}")
        else:
            print(f"\n{titulo}: {r[clave]['total']}" + (f", por parecido con {', '.join(parecidos)}" if parecidos else ""))
        for i, d in enumerate(r[clave]["lista"], 1):
            if clave == "cervezas":
                print(f"{i:3}. {d['nombre']} · {d['abv']} % · {'; '.join(d['platos'])}"
                      + (f"\n     coincide con: {d['coincide']}" if "coincide" in d else ""))
            else:
                aviso = ", nota poco fiable" if d["votos"] < 10 else ""
                print(f"{i:3}. {d['nombre']} · {d['bodega']} · {d['tipo']} · {d['pais']} {d.get('anio', '')}\n"
                      f"     {d['media']} ({d['votos']} votos{aviso}) · {', '.join(d['platos'])}")
