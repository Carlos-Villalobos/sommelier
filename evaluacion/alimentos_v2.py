"""Tabla de alimentos y platos con las categorías de los vinos que les corresponden.

El modelo de significado confunde muchos platos españoles; esta tabla se consulta antes. Cada línea lleva las categorías
y los alimentos separados por comas.
"""

# lo que dice de qué está hecho el plato
INGREDIENTES = """
Aves: pollo, gallina, pavo, pularda, capón, picantón, alitas
Aves, Caza: pato, oca, magret, confit, codorniz, perdiz, faisán, pichón, paloma, becada
Caza: ciervo, venado, corzo, gamo, jabalí, conejo, liebre, rebeco
Ternera y vacuno: vaca, vacuno, buey, res, novillo, chuletón, entrecot, roast beef, rabo de toro, ropa vieja, cecina
Ternera y vacuno, Ternera lechal: ternera, cachopo, osobuco, ossobuco
Cordero: cordero, lechazo, cabrito, ternasco, borrego
Cerdo: cerdo, cochinillo, lechón, lacón, panceta, tocino, torreznos, papada, codillo, secreto, presa ibérica, pluma ibérica, bacon, beicon, botillo
Embutido: jamón, chorizo, salchichón, fuet, longaniza, lomo embuchado, sobrasada, butifarra, morcilla, mortadela, salami, morcón, embutidos, fiambre, salchicha
Pescado blanco, Pescado, Pescado y marisco: merluza, bacalao, rodaballo, lubina, dorada, lenguado, rape, corvina, mero, besugo, pescadilla, gallo, cabracho, pargo, raya, congrio, tilapia, panga, cazón, kokotxas, cocochas, pescado, pescaíto
Pescado azul, Pescado, Pescado y marisco: salmón, atún, bonito, caballa, sardina, boquerón, anchoa, trucha, pez espada, emperador, arenque, jurel, anguila, angulas, palometa, melva, marmitako, sushi, sashimi, poke
Marisco, Pescado y marisco: gamba, langostino, bogavante, langosta, cigala, camarón, quisquilla, cangrejo, centollo, nécora, buey de mar, percebe, mejillón, almeja, berberecho, ostra, vieira, zamburiña, navaja, calamar, chipirón, sepia, pulpo, marisco, zarzuela, carabinero, chopito, coquina, erizo de mar, paella, arroz negro, arroz a banda, fideuá
Pasta: pasta, macarrones, espaguetis, tallarines, raviolis, tortellini, canelones, lasaña, ñoquis, fideos, carbonara, boloñesa
Setas: seta, champiñón, boletus, níscalo, trufa, rebozuelo, portobello
Comida vegetariana: verdura, berenjena, calabacín, alcachofa, espárrago, espinaca, acelga, brócoli, coliflor, calabaza, puerro, pimiento, pisto, escalivada, menestra, gazpacho, salmorejo, ajoblanco, parrillada de verduras, falafel, hummus, tofu, seitán, lentejas, garbanzos, alubias, judías, habas, guisantes, quinoa, cuscús, ensalada, aguacate, guacamole, tortilla de patatas, tortilla española, vegetal, legumbre
Comida picante: curry, chili, tikka masala, vindaloo, kimchi, wasabi, pad thai, tacos, burrito, enchilada, fajita, jalapeño, picante, mole, mapo
Queso azul: queso azul, roquefort, gorgonzola, cabrales, stilton, valdeón, gamoneu, picón
Queso de cabra: queso de cabra, rulo de cabra, majorero, payoyo
Queso tierno: queso fresco, queso tierno, queso de burgos, mozzarella, burrata, requesón, ricotta, camembert, brie, torta del casar, queso crema, feta, tetilla
Queso curado, Queso madurado: queso curado, queso viejo, manchego, parmesano, idiazábal, zamorano, roncal, pecorino, gruyer, emmental, cheddar, gouda, comté
Queso tierno, Queso madurado, Queso curado: queso, fondue, raclette, provolone
Picoteo, Entrantes: aceituna, frutos secos, almendra, patatas fritas, encurtido, nachos, canapé, tapa
Postre dulce, Postre: tarta, pastel, bizcocho, brownie, coulant, tiramisú, natillas, flan, crema catalana, arroz con leche, helado, torrija, turrón, churros, buñuelos, magdalena, galleta, chocolate, trufas de chocolate, tocino de cielo, leche frita, tarta de queso, cheesecake, crepes dulces, filloas, mazapán, polvorón, profiteroles, milhojas, ensaimada, roscón, hojaldre dulce, postre, caramelo, dulce de leche, mousse, membrillo, tarta de santiago, yemas, sobao, quesada
Postre de fruta, Fruta: macedonia, fruta, fresa, manzana asada, melocotón, piña, pera, tarta de manzana, tarta de limón, compota, sorbete, melón, sandía, higo, cereza, frambuesa
"""

# platos y cortes que dependen del ingrediente: solo cuentan si la frase no nombra ninguno de los anteriores
POR_DEFECTO = """
Ternera y vacuno: hamburguesa, solomillo, bistec, filete, carne, churrasco, chuleta, albóndigas, steak tartar, carpaccio, estofado, callos, ragú, kebab, lomo
Cerdo: costillas, ramen, manitas, san jacobo, cocido, fabada, cachelos, migas
Cerdo, Aves: croquetas, empanadillas, dumplings, gyozas, comida china, comida asiática
Barbacoa, Ternera y vacuno: barbacoa, asado, parrillada
Pescado y marisco, Marisco: ceviche, caldereta, suquet
Pescado azul, Pescado y marisco: escabeche
Pescado azul, Ternera y vacuno, Cerdo: empanada
Comida vegetariana, Pasta: pizza
Comida vegetariana: risotto, sopa, crema, puré, arroz, tortilla, revuelto, quiche, bocadillo
Comida picante: comida mexicana, comida india, comida tailandesa
Pasta: comida italiana
"""


def variantes(alimento):
    """Singular y plural de la primera palabra: el analizador no siempre les da la misma raíz («seta», «setas»)."""
    primera, *resto = alimento.split(" ")
    if primera.endswith("s"):
        otra = primera[:-1]
    elif primera.endswith("z"):
        otra = primera[:-1] + "ces"
    else:
        otra = primera + ("s" if primera[-1] in "aeiouáéíóú" else "es")
    return [alimento, " ".join([otra, *resto])]


def leer_tabla(texto):
    """Pares (alimento, categorías)."""
    for linea in texto.strip().splitlines():
        categorias, alimentos = linea.split(": ")
        for a in alimentos.split(", "):
            for forma in variantes(a):
                yield forma, categorias.split(", ")
