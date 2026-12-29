# Sumiller: qué beber con cada comida

Práctica de Recuperación Avanzada de la Información (Máster en Sistemas Inteligentes, USAL): un buscador con Elasticsearch que recibe una comida y recomienda vinos y cervezas.

Entiende frases como «tinto argentino con cuerpo para un asado» y separa el tipo, el país, el cuerpo y la comida. Todo funciona en local.

![Página web del Sumiller con una búsqueda](docs/captura.jpg)

Pulsa en cada apartado para desplegarlo.

<details>
<summary><b>Instalación</b></summary>

### Requisitos

- Ubuntu 24.04 con permisos de `sudo` y 4 GB de memoria como mínimo.
- Unos 300 MB de descarga para los datos y 1,2 GB para el modelo, además de las librerías.
- No hace falta tarjeta gráfica ni ninguna clave de API.

En un Mac se puede crear la máquina con [OrbStack](https://orbstack.dev):

```bash
orb create ubuntu:noble elastic-rai
orb -m elastic-rai
```

### Pasos

```bash
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/Carlos-Villalobos/sommelier.git
cd sommelier
bash instalar.sh                    # Elasticsearch 9 y las librerías, en ~/rai
~/rai/bin/python descargar.py       # descarga los datos y comprueba los de X-Wines
~/rai/bin/python preparar.py        # limpia y traduce los datos
~/rai/bin/python vectorizar.py      # calcula los vectores: de 3 a 5 minutos
~/rai/bin/python indexar.py         # crea los índices: unos 4 minutos
```

`instalar.sh` sustituye la configuración de Elasticsearch que haya en la máquina e `indexar.py` borra y vuelve a crear los índices `vinos`, `cervezas` y `platos`. Conviene usar una máquina dedicada.

Elasticsearch queda sin contraseña porque solo acepta conexiones desde la propia máquina. Hay que activar la seguridad si se abre a la red.

</details>

<details>
<summary><b>Uso</b></summary>

### Página web

```bash
~/rai/bin/python web.py
```

Se abre en `http://localhost:8000`. Al entrar muestra los 10 vinos mejor valorados y 10 cervezas del catálogo. Después de buscar, una línea indica qué comida ha entendido y los filtros de la izquierda (bebida, tipo, país, cuerpo, acidez y años) se rellenan solos. Se pueden cambiar.

Si no conoce un plato, pregunta qué lleva en lugar de adivinarlo. Con «tacos» o «empanada» a secas, pregunta de qué son.

### Terminal

```bash
~/rai/bin/python buscar.py "tinto argentino con cuerpo para un asado"
~/rai/bin/python buscar.py "cerveza con chocolate"
```

### Pruebas y evaluación

```bash
~/rai/bin/python pruebas.py                    # 68 comprobaciones
~/rai/bin/python evaluar.py                    # las 40 comidas de la primera lista
~/rai/bin/python evaluar.py comidas_nuevas     # las 20 comidas de la segunda lista
~/rai/bin/python evaluar.py comidas_3          # las 20 comidas de la tercera lista
```

El modelo ocupa más de 2 GB y solo cabe una vez en memoria. Hay que cerrar la página con Ctrl+C antes de ejecutar otro de estos programas; si no, avisan y no arrancan.

</details>

<details>
<summary><b>Datos</b></summary>

| Fuente | Contenido | Tamaño | Licencia |
|---|---|---:|---|
| [X-Wines](https://doi.org/10.3390/bdcc7010020) | Bodega, uvas, región, cuerpo, acidez, platos recomendados y valoraciones | 100.646 vinos y 21.013.536 valoraciones | CC0 |
| BrewDog, por [PunkAPI](https://punkapi.dev) | Descripción, platos recomendados, graduación, maltas y lúpulos | 415 cervezas | MIT en el repositorio; los textos son de BrewDog |

Los datos no están en el repositorio: los descarga `descargar.py`. `preparar.py` traduce las categorías al español, une las repetidas y marca las añadas con un número de votos imposible.

La nota de cada vino se acerca a la media general cuando tiene pocos votos. Así, un vino con una sola valoración de 5 no queda el primero.

</details>

<details>
<summary><b>Diseño y arquitectura</b></summary>

```text
Preparación
  descargar.py  ->  preparar.py  ->  vectorizar.py  ->  indexar.py  ->  Elasticsearch

Búsqueda
  frase  ->  interpretar  ->  filtros + comida  ->  Elasticsearch  ->  vinos y cervezas
```

| Índice | Documentos | Contenido |
|---|---:|---|
| `vinos` | 100.646 | Ficha del vino, con 1.006.211 añadas anidadas |
| `cervezas` | 415 | Ficha de la cerveza y un vector por cada plato, más otro para su sabor |
| `platos` | 29 | Categorías de plato con 100 vinos o más, cada una con su vector |

| Archivo | Función |
|---|---|
| [instalar.sh](instalar.sh) | Instala Elasticsearch y las librerías |
| [descargar.py](descargar.py), [preparar.py](preparar.py) | Obtienen y limpian los datos |
| [vectorizar.py](vectorizar.py), [indexar.py](indexar.py) | Calculan los vectores y crean los índices |
| [alimentos.py](alimentos.py) | Tabla que relaciona alimentos con categorías de plato |
| [buscar.py](buscar.py) | Interpreta la frase y busca |
| [web.py](web.py), [web.html](web.html), [fondo.svg](fondo.svg) | Página web |
| [pruebas.py](pruebas.py), [evaluar.py](evaluar.py) | Comprobaciones y evaluación |
| [evaluacion/](evaluacion) | Listas de comidas, resultados y versiones anteriores del buscador |

</details>

<details>
<summary><b>Estrategias de búsqueda</b></summary>

- **Filtros exactos:** tipo, país, año, cuerpo y acidez.
- **`palabras`:** busca la comida en los platos de cada ficha.
- **`significado`:** compara vectores del modelo [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B). Relaciona comidas en español con platos en inglés.
- **`hibrido`:** es el modo que se usa. En los vinos consulta primero la tabla de alimentos, después las palabras y al final el significado. En las cervezas combina las listas de palabras y significado con Reciprocal Rank Fusion, y pone delante las que llevan la carne o el pescado de la comida.

</details>

<details>
<summary><b>Evaluación y resultados</b></summary>

P@10 es el porcentaje de aciertos entre los 10 primeros resultados. Un resultado acierta si su ficha recomienda alguno de los platos aceptados para esa comida. En los vinos, también debe coincidir el tipo.

Hay tres listas de comidas:

- **Primera:** 40 comidas corrientes. Sirvió para encontrar y corregir fallos.
- **Segunda:** 20 platos regionales españoles, sorteados entre los de Wikipedia.
- **Tercera:** 20 platos de varios países, también sorteados.

| Vinos, P@10 | Primera | Segunda | Tercera |
|---|---:|---:|---:|
| Azar | 25,1 % | 15,4 % | 37,6 % |
| Híbrido, versión inicial | 46,8 % * | 27,0 % * | 55,5 % * |
| Híbrido, segunda versión | 84,3 % | 20,0 % * | 53,0 % * |
| Híbrido, versión actual | 90,8 % | 23,0 % | **57,0 %** * |

| Cervezas, P@10 | Primera | Segunda | Tercera |
|---|---:|---:|---:|
| Azar | 6,4 % | 5,7 % | 9,9 % |
| Híbrido, versión inicial | 25,3 % * | 17,5 % * | 30,0 % * |
| Híbrido, segunda versión | 27,0 % | 18,0 % * | 32,5 % * |
| Híbrido, versión actual | 48,5 % | 21,0 % | **43,5 %** * |

\* Medido a ciegas: esa versión se hizo sin conocer las comidas. Los demás valores son optimistas.

A ciegas, la versión actual supera al azar en las dos bebidas. En cervezas también mejora a las versiones anteriores. En vinos no se puede afirmar que mejore a la inicial, porque la diferencia es de 1,5 puntos y cabe en el margen de error.

El buscador acierta mucho más con los alimentos que reconoce su tabla. Con los demás, los vinos no se distinguen del azar.

Por eso la página pregunta cuando no conoce un plato. El efecto de esa pregunta en el acierto todavía no se ha medido.

Las listas y los resultados están en [evaluacion/](evaluacion).

</details>

<details>
<summary><b>Limitaciones y mejoras</b></summary>

- Se mide si el buscador encuentra lo que recomiendan X-Wines y BrewDog, no la opinión de un sumiller.
- La tabla de alimentos tiene errores conocidos: toma «lomo en adobo» por ternera y confunde «tacos dorados» con la dorada.
- Con 40 y 20 comidas, las diferencias pequeñas pueden deberse al azar.
- Los estilos de cerveza, como «cerveza negra» o «ipa», se buscan como si fueran comida.
- No hay precios, así que «vino barato» no se puede responder.
- Las 415 cervezas son de una sola marca, la escocesa BrewDog. No representan las de otros países, como México, y por eso el filtro de país solo se aplica a los vinos.
- Las cervezas no tienen notas, y sus platos aparecen en inglés.
- Con 4 GB, la memoria queda muy justa mientras la página está abierta.

La principal mejora futura es ampliar la base de datos:

- **Vinos:** precio, dulzor y más fichas de los países con pocos vinos.
- **Cervezas:** otras marcas y países, con su estilo y valoraciones.
- **Licores y destilados:** tequila, mezcal, ron, whisky, ginebra o vermut, con su propia lista de resultados.
- **Comidas:** más platos regionales y de otros países en la tabla de alimentos.

</details>

<details>
<summary><b>Referencias</b></summary>

- Cormack, G. V., Clarke, C. L. A. y Buettcher, S. (2009). [Reciprocal rank fusion outperforms Condorcet and individual rank learning methods](https://doi.org/10.1145/1571941.1572114). *SIGIR*.
- de Azambuja, R. X., Morais, A. J. y Filipe, V. (2023). [X-Wines: A Wine Dataset for Recommender Systems and Machine Learning](https://doi.org/10.3390/bdcc7010020). *Big Data and Cognitive Computing*, 7(1), 20.
- Robertson, S. y Zaragoza, H. (2009). [The Probabilistic Relevance Framework: BM25 and Beyond](https://doi.org/10.1561/1500000019). *Foundations and Trends in Information Retrieval*, 4(1-2).
- Zhang, Y. et al. (2025). [Qwen3 Embedding: Advancing Text Embedding and Reranking Through Foundation Models](https://arxiv.org/abs/2506.05176). arXiv:2506.05176.

</details>

## Licencia

El código tiene licencia [MIT](LICENSE). Los datos conservan la de sus autores.
