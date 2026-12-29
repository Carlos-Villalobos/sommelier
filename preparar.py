"""Limpia los datos y crea datos/vinos.jsonl y datos/cervezas.jsonl. Uso: python preparar.py"""
import ast
import json
import tempfile
import zipfile
from pathlib import Path

import duckdb
from babel import Locale

DATOS = Path(__file__).with_name("datos")
CONFIANZA = 20      # votos con la nota media de la colección que se suman a cada vino: con pocos votos, la nota pesa menos
PAISES = Locale("es").territories

TIPOS = {"Red": "Tinto", "White": "Blanco", "Rosé": "Rosado", "Sparkling": "Espumoso", "Dessert": "Dulce",
         "Dessert/Port": "Generoso"}
CUERPO = {"Very light-bodied": "Muy ligero", "Light-bodied": "Ligero", "Medium-bodied": "Medio",
          "Full-bodied": "Con cuerpo", "Very full-bodied": "Con mucho cuerpo"}
ACIDEZ = {"Low": "Baja", "Medium": "Media", "High": "Alta"}
PLATOS = {
    "Poultry": "Aves", "Beef": "Ternera y vacuno", "Lamb": "Cordero", "Game Meat": "Caza", "Pork": "Cerdo",
    "Shellfish": "Marisco", "Veal": "Ternera lechal", "Pasta": "Pasta", "Rich Fish": "Pescado azul",
    "Vegetarian": "Comida vegetariana", "Cured Meat": "Embutido", "Spicy Food": "Comida picante",
    "Soft Cheese": "Queso tierno", "Maturated Cheese": "Queso madurado", "Hard Cheese": "Queso curado",
    "Lean Fish": "Pescado blanco", "Appetizer": "Entrantes", "Snack": "Picoteo", "Sweet Dessert": "Postre dulce",
    "Goat Cheese": "Queso de cabra", "Mushrooms": "Setas", "Blue Cheese": "Queso azul",
    "Fruit Dessert": "Postre de fruta", "Dessert": "Postre", "Fruit": "Fruta", "Fish": "Pescado",
    "Barbecue": "Barbacoa", "Seafood": "Pescado y marisco", "Cheese": "Queso", "Salad": "Ensalada", "Pizza": "Pizza",
    "Mild Cheese": "Queso suave", "Aperitif": "Aperitivo", "Chicken": "Pollo", "Codfish": "Bacalao",
    "Risotto": "Risotto", "Lasagna": "Lasaña", "Tagliatelle": "Tallarines", "Soufflé": "Suflé", "Cake": "Tarta",
    "Medium-cured Cheese": "Queso semicurado", "Cookies": "Galletas", "Sushi": "Sushi", "Meat": "Carne",
    "Citric Dessert": "Postre de cítricos", "Chocolate": "Chocolate", "Sashimi": "Sashimi", "Grilled": "Parrilla",
    "Tomato Dishes": "Platos con tomate", "Light Stews": "Guisos ligeros", "Duck": "Pato", "Ham": "Jamón",
    "Baked Potato": "Patata asada", "Cream": "Nata", "French Fries": "Patatas fritas", "Cold Cuts": "Fiambre",
    "Asian Food": "Comida asiática", "Chestnut": "Castañas", "Paella": "Paella", "Yakissoba": "Yakisoba",
    "Roast": "Asado", "Spiced Fruit Cake": "Tarta de frutas con especias", "Dried Fruits": "Frutos secos",
    "Eggplant Parmigiana": "Berenjenas a la parmesana", "Beans": "Alubias", "Curry Chicken": "Pollo al curry",
}


def guardar(nombre, documentos):
    ruta = DATOS / nombre
    ruta.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in documentos), encoding="utf-8")
    print(len(documentos), "en", nombre)


def preparar_vinos(carpeta):
    for z in ("XWines_Full_100K_wines.zip", "XWines_Full_21M_ratings.zip"):
        zipfile.ZipFile(DATOS / z).extractall(carpeta)
    db = duckdb.connect()
    db.execute("""CREATE TABLE notas AS SELECT WineID::INT id, Vintage anada, count(*) votos, avg(Rating::DOUBLE) media
                  FROM read_csv(?, all_varchar=true, header=true) GROUP BY ALL""",
               [f"{carpeta}/XWines_Full_21M_ratings.csv"])
    general = db.execute("SELECT sum(votos * media) / sum(votos) FROM notas").fetchone()[0]

    def nota(votos, media):
        return round((votos * media + CONFIANZA * general) / (votos + CONFIANZA), 3)

    totales = {i: (v, m) for i, v, m in db.execute(
        "SELECT id, sum(votos)::INT, sum(votos * media) / sum(votos) FROM notas GROUP BY id").fetchall()}
    # shortcut: una añada anterior a 2005 es dudosa si tiene 50 votos o más y 20 veces los de las añadas contiguas; la
    # regla también puede marcar alguna añada famosa de verdad, revisarla a mano si importa un caso concreto
    anadas = {}
    for i, anio, votos, media, dudosa in db.execute("""
            SELECT id, anio, votos, media,
                   anio < 2005 AND votos >= 50 AND votos > 20 * greatest(coalesce(lag(votos) OVER v, 1),
                                                                         coalesce(lead(votos) OVER v, 1))
            FROM (SELECT *, try_cast(anada AS INT) anio FROM notas) WHERE anio IS NOT NULL
            WINDOW v AS (PARTITION BY id ORDER BY anio) ORDER BY id, anio""").fetchall():
        anadas.setdefault(i, []).append({"anio": anio, "votos": votos, "media": round(media, 2),
                                         "nota": nota(votos, media), "dudosa": dudosa})
    cursor = db.execute("""SELECT WineID::INT WineID, * EXCLUDE (WineID)
                           FROM read_csv(?, all_varchar=true, header=true) ORDER BY 1""",
                        [f"{carpeta}/XWines_Full_100K_wines.csv"])
    columnas = [c[0] for c in cursor.description]
    vinos = []
    for fila in cursor.fetchall():
        w = dict(zip(columnas, fila))
        votos, media = totales[w["WineID"]]
        abv = float(w["ABV"])
        vinos.append({
            "id": w["WineID"], "nombre": w["WineName"], "bodega": w["WineryName"], "tipo": TIPOS[w["Type"]],
            "uvas": ast.literal_eval(w["Grapes"]), "cuerpo": CUERPO[w["Body"]], "acidez": ACIDEZ[w["Acidity"]],
            "abv": abv if abv <= 25 else None,      # por encima de 25 % no es vino: error de los datos
            "pais": PAISES["GB" if w["Code"] == "UK" else w["Code"]], "region": w["RegionName"],
            "platos": [PLATOS[p.strip()] for p in ast.literal_eval(w["Harmonize"])],
            "votos": votos, "media": round(media, 2), "nota": nota(votos, media),
            "anadas": anadas.get(w["WineID"], [])})
    return vinos


def preparar_cervezas():
    return [{
        "id": c["id"], "nombre": c["name"], "lema": c["tagline"], "descripcion": c["description"],
        "platos": c["food_pairing"], "consejos": c["brewers_tips"], "abv": c["abv"], "ibu": c["ibu"], "ebc": c["ebc"],
        "anio": int(c["first_brewed"][-4:]),
        "maltas": sorted({m["name"] for m in c["ingredients"]["malt"]}),
        "lupulos": sorted({h["name"] for h in c["ingredients"]["hops"]}),
    } for c in json.loads((DATOS / "brewdog.json").read_text(encoding="utf-8"))]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:      # el CSV de notas ocupa 1,1 GB descomprimido
        guardar("vinos.jsonl", preparar_vinos(carpeta))
    guardar("cervezas.jsonl", preparar_cervezas())
