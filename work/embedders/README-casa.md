# Embedders sobre la memoria real: benchmark con vika-memoria

Fecha: 2026-11-30 · Rama: `feature/embedders-locales` · Corpus: `vika-memoria-2026-11-30`
(52 notas reales, 28 queries juzgadas) · Backend: SQLite + sqlite-vec · Modos: vector y hybrid ·
Host: Windows 11, AMD64 12 hilos, 23.9 GiB, Python 3.12.10, FastEmbed 0.9.1.

El informe anterior (`README.md`) midió los modelos con el corpus del fork:
`multilingual-retrieval-v2`, 17 notas inventadas en ocho idiomas con el inglés como centro. Sirve
para comparar modelos entre sí, pero no responde la pregunta de la casa. Esta corrida sí: las 52
notas reales de `vika-memoria`, escritas en castellano con documentación técnica en inglés y
rastros de ruso, y 28 queries que son las que se hacen de verdad — con juicio de relevancia.

Todo el código de medición es el del fork, sin tocar `src/` ni `test-int/`. Los plugins externos
`house_probe.py` y `house_corpus.py` aportan lo que el arnés no tiene: el marcador
`real_embedder` (sin él, `test-int/conftest.py` mide un hash), el storage sin `dbstat`, el corpus
de la casa y el catálogo de modelos candidatos.

## El corpus y sus juicios

- **Documentos:** las 52 notas del repo, cuerpo sin frontmatter, título del `# H1`, permalink
  derivado de la ruta. Entran las personas, los proyectos, los índices, las jornadas, el estudio y
  la documentación del propio método: la mezcla que hay, sin curar.
- **Queries:** 14 de mismo idioma (castellano), 6 cross-language (3 en inglés y 3 en ruso contra
  notas en castellano), 2 mixtas, 2 de frontera de chunk sobre las notas largas (metodología y
  acuerdos diarios) y 4 negativas.
- **Negativas** verificadas contra el corpus entero: `borscht`, `playstation`, `moscú` y
  `wireguard` no aparecen en ninguna nota. La de `wireguard` es la más dura a propósito, porque
  menciona "router" y el router sí está documentado.
- **Un solo anotador: yo.** Una de las 28 es floja y hay que decirlo: `es-jornada-28nov` se
  responde casi copiando el título de la nota ("28 de noviembre" contra "Jornada del 28-nov-2026").
  Es un gimme léxico que infla un poco el mismo-idioma de todos los modelos por igual — no cambia el
  orden, pero cuando el set crezca a ~80 conviene reemplazarla por una paráfrasis. Las queries son paráfrasis, no copias del título, y los términos
  técnicos son los que usa un humano buscando. Aun así es un juicio subjetivo: si algo de esto se
  promueve a decisión de la casa, conviene que Andréy agregue sus propias queries y que el set
  crezca a ~80 antes de congelar el modelo.

## Calidad sobre la memoria real (vector, corte 0.55)

| Modelo | recall@5 | MRR@10 | wrong top | FP negativas | vacío aceptado |
| --- | ---: | ---: | ---: | ---: | ---: |
| BGE small en (baseline actual) | 0.604 | 0.499 | 0.583 | 1.000 | 0.000 |
| MiniLM multilingual | 0.917 | 0.842 | 0.208 | 0.000 | 0.542 |
| MPNet multilingual | 0.917 | 0.793 | 0.292 | 0.250 | 0.542 |
| E5 large | 0.958 | 0.912 | 0.125 | 1.000 | 0.000 |
| Qwen3-0.6B int8 | 1.000 | 0.958 | 0.083 | 0.000 | 0.375 |
| potion multilingual 128M | 0.938 | 0.776 | 0.333 | 0.000 | 0.708 |
| Jina v3 | 1.000 | 0.938 | 0.125 | 0.000 | 0.542 |
| EmbeddingGemma 300M | 1.000 | 0.896 | 0.208 | 0.000 | 0.792 |

## Por rebanada (vector, corte 0.55)

| Modelo | mismo idioma MRR | cross MRR | ruso MRR | negativas FP |
| --- | ---: | ---: | ---: | ---: |
| BGE small en (baseline actual) | 0.486 | 0.389 | 0.000 | 1.000 |
| MiniLM multilingual | 0.964 | 0.667 | 0.333 | 0.000 |
| MPNet multilingual | 0.860 | 0.728 | 0.456 | 0.250 |
| E5 large | 0.946 | 0.857 | 0.714 | 1.000 |
| Qwen3-0.6B int8 | 0.964 | 0.917 | 0.833 | 0.000 |
| potion multilingual 128M | 0.806 | 0.667 | 0.500 | 0.000 |
| Jina v3 | 0.964 | 0.917 | 0.833 | 0.000 |
| EmbeddingGemma 300M | 0.964 | 0.833 | 0.833 | 0.000 |

## Costo de ejecución (vector, 52 notas)

| Modelo | dims | cold load | indexar 52 notas | notas/s | RSS tras load | pico RSS | cache HF | storage* | p50 | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BGE small en (baseline actual) | 384 | 0.35 s | 39.2 s | 1.32 | 173 MB | 495 MB | 67 MB | 2 MB | 32 ms | 41 ms |
| MiniLM multilingual | 384 | 1.07 s | 13.3 s | 3.91 | 552 MB | 944 MB | 252 MB | 2 MB | 31 ms | 35 ms |
| MPNet multilingual | 768 | 2.40 s | 86.2 s | 0.60 | 1481 MB | 2152 MB | 1127 MB | 3 MB | 64 ms | 89 ms |
| E5 large | 1024 | 3.79 s | 315.6 s | 0.16 | 1586 MB | 1924 MB | 2253 MB | 4 MB | 186 ms | 241 ms |
| Qwen3-0.6B int8 | 1024 | 5.16 s | 607.2 s | 0.09 | 1184 MB | 2025 MB | 1132 MB | 4 MB | 3191 ms | 3468 ms |
| potion multilingual 128M | 256 | 38.83 s | 2.8 s | 18.63 | 1037 MB | 1465 MB | 531 MB | 1 MB | 24 ms | 32 ms |
| Jina v3 | 1024 | 58.23 s | 427.0 s | 0.12 | 2577 MB | 5369 MB | 2310 MB | 4 MB | 1551 ms | 1921 ms |
| EmbeddingGemma 300M | 768 | 39.11 s | 112.3 s | 0.46 | 762 MB | 1115 MB | 1256 MB | 3 MB | 93 ms | 116 ms |

\* storage es payload bytes (LENGTH de columnas TEXT/BLOB, sin la vtab vec0), no páginas de
b-tree: el SQLite de Windows no trae `dbstat`.

`cold load` de potion, Jina y Gemma (38–58 s) incluye la descarga del modelo: era la primera vez
que se cargaban en esta PC. Una vez en cache, el costo por proceso es el del arranque de
onnxruntime, del orden de 1–5 s como los demás.

Qwen3 corrió además con el presupuesto real de hilos de la PC (`HOUSE_BENCH_THREADS=8`, el factory
usa `min(8, cpus-2)`): el indexado baja de 607 s a 259 s (0.20 notas/s) y la consulta de 3.2 s a
1.4 s de p50. Sigue sin ser usable como default interactivo.

## Hybrid frente a vector (mismos modelos, corte calibrado)

| Modelo | modo | recall@5 | MRR@10 | vacío aceptado | FP negativas |
| --- | --- | ---: | ---: | ---: | ---: |
| BGE small en | vector | 0.604 | 0.499 | 0.000 | 1.000 |
| BGE small en | hybrid | 0.688 | 0.589 | 0.000 | 1.000 |
| MiniLM | vector | 0.917 | 0.842 | 0.208 | 0.000 |
| MiniLM | hybrid | 0.833 | 0.726 | 0.042 | 0.750 |
| EmbeddingGemma 300M | vector | 1.000 | 0.896 | 0.292 | 0.000 |
| EmbeddingGemma 300M | hybrid | 0.917 | 0.767 | 0.083 | 0.750 |

La fusión léxica, que en el corpus del fork ayudaba, acá **empeora las dos cosas**: baja el recall
(un resultado de FTS bien puntuado desplaza al correcto) y devuelve falsos positivos en las queries
fuera de dominio. Ese segundo efecto es mecanismo, no medición por query: los artefactos guardan
los puntajes agregados, no qué nota devolvió cada negativa, y la fusión combina el score léxico con
30% del vectorial — es esperable que una negativa que comparte una palabra con una nota ("router")
la suba por encima del corte. Para confirmarlo haría falta guardar las observaciones; queda como
pendiente. Con un embedder multilingüe decente, el modo `vector` es el que mejor rankea y el que
mejor rechaza ruido.

## Calibración de umbral (vector)

| Modelo | corte | recall@5 | vacío aceptado | FP negativas |
| --- | ---: | ---: | ---: | ---: |
| MiniLM | 0.55 | 0.917 | 0.542 | 0.000 |
| MiniLM | 0.45 | 0.917 | 0.208 | 0.000 |
| MiniLM | 0.40 | 0.917 | 0.042 | 0.250 |
| MiniLM | 0.35 | 0.917 | 0.000 | 1.000 |
| MPNet | 0.55 | 0.917 | 0.542 | 0.250 |
| MPNet | 0.45 | 0.917 | 0.167 | 0.250 |
| MPNet | 0.35 | 0.917 | 0.042 | 0.500 |
| potion | 0.55 | 0.938 | 0.708 | 0.000 |
| potion | 0.45 | 0.938 | 0.417 | 0.250 |
| potion | 0.35 | 0.938 | 0.292 | 0.250 |
| EmbeddingGemma | 0.55 | 1.000 | 0.792 | 0.000 |
| EmbeddingGemma | 0.45 | 1.000 | 0.375 | 0.000 |
| EmbeddingGemma | 0.40 | 1.000 | 0.292 | 0.000 |
| EmbeddingGemma | 0.35 | 1.000 | 0.167 | 0.250 |

| Qwen3 | 0.55 | 1.000 | 0.375 | 0.000 |
| Qwen3 | 0.45 | 1.000 | 0.125 | 0.500 |

BGE y E5 tienen otra escala: con 0.55 aceptan las cuatro negativas. Qwen sí se calibró un escalón
más (0.45, con los 8 hilos): mantiene recall 1.0 y MRR 0.958, el vacío baja a 12.5%, pero se le
cuelan dos de las cuatro negativas. Su piso usable queda entre 0.45 y 0.55 — y como además cuesta
3.2 s por consulta, no cambia la decisión. Jina no se calibró debajo de 0.55 (cada corrida cuesta
6–9 minutos acá); con 0.542 de vacío se sabe que también necesita un corte más bajo.

## Lo que dicen los números

**El default actual es el peor embedder posible para esta memoria.** BGE small en es un modelo de
inglés: con las notas de la casa saca 0.604 de recall, MRR 0.499, y en las tres queries en ruso
acierta cero. Peor: acepta las cuatro negativas con score ≥ 0.55, o sea que cualquier consulta
fuera de tema devuelve una nota con confianza. No es un problema de calibración —bajando el corte
empeora— sino de idioma.

**MiniLM sigue siendo el mejor costo/calidad.** 0.917 de recall y 0.842 de MRR, cero falsos
positivos, 3.9 notas/s y 31 ms por consulta. Con 0.55 deja vacías 13 de 24 positivas (54%), así que
en la casa hay que bajarlo: a 0.45 el vacío cae a 21% sin ningún falso positivo; a 0.40 queda en 4%
pero aparece una negativa. **0.45 es el punto donde no se pierde ni una negativa y se recupera la
mayoría de las respuestas.**

**EmbeddingGemma 300M es el salto de calidad real.** Recall 1.0 y MRR 0.896 sin falsos positivos en
0.40–0.45, y en ruso 0.833 contra 0.333 de MiniLM. Cuesta 8x el indexado (112 s por 52 notas, o sea
~22 min para 600), 93 ms por consulta y 768 dimensiones — hay que rehacer la tabla de vectores y
duplicar el almacenamiento. Para una memoria personal que se indexa de noche, es un precio
razonable; para el bucle interactivo, 93 ms sigue siendo imperceptible.

**Qwen3 y Jina rankean mejor pero no se pueden usar acá.** Qwen3 da el mejor MRR (0.958) y el mejor
ruso (0.833) con 1.2 GB de RSS, pero 3.2 s por consulta y 13 minutos para indexar 52 notas (4:19
con los 8 hilos de la PC). Jina v3 llega a 0.938 con 5.4 GB de pico y 1.5 s por consulta, encima con licencia
CC BY-NC. Los dos quedan como referencia de techo, no como candidatos.

**potion-128M es la sorpresa de velocidad y la decepción de calidad.** Indexa 18.6 notas/s y
responde en 24 ms con 256 dimensiones, pero su MRR es 0.776, deja vacío el 71% a 0.55 y no separa
bien las negativas. Sirve para un índice gigante y descartable, no para la memoria que se consulta
todo el día.

**MPNet y E5 no aportan nada nuevo.** MPNet empata el recall de MiniLM con peor MRR y el doble de
memoria, pero indexa a un sexto de la velocidad (0.60 notas/s contra 3.91); E5 mejora el ranking
pero acepta todas las negativas y es 24x más lento de indexar que MiniLM (8x más que BGE).

## Recomendación

1. **Cambiar el default de la casa a MiniLM con `semantic_min_similarity = 0.45`.** Misma dimensión
   que BGE (384), sin migración de esquema, y el techo de calidad por costo está claro. La
   ganancia contra BGE en esta memoria es de +31 puntos de recall, +34 de MRR y la desaparición de
   los falsos positivos.
2. **Buscar en modo `vector`, no `hybrid`.** Con un embedder multilingüe, la fusión léxica acá
   empeora el ranking y reintroduce falsos positivos. Si la casa quiere hybrid, primero hay que
   calibrar la fusión y el corte juntos; hoy no está medido.
3. **Dejar EmbeddingGemma 300M como upgrade condicionado** a que Andréy confirme que el ruso y el
   cross-language importan lo suficiente para pagar 8x el indexado y 768 dimensiones. Mi opinión:
   con 52 notas es un lujo barato; con 600 sigue siendo viable de noche. Pero la evidencia rusa son
   tres queries, y no alcanza para decidir sola.
4. **Antes de congelar: ampliar el set juzgado.** 28 queries con un solo anotador son direccionales.
   Lo honesto es que Andréy escriba 20–30 queries suyas sobre las mismas notas, se sumen al corpus
   y se repita la comparación MiniLM vs Gemma. Si el orden no cambia, el modelo queda decidido con
   algo más que mi criterio.

El umbral no es portable ni entre modelos ni entre corpus: el 0.55 que el doc del fork usa para
BGE equivale a vaciar la mitad de las búsquedas con MiniLM sobre la memoria real. Va con el modelo,
en el mismo cambio de config, y va con el corpus con el que se midió.

## Cómo se reproduce

```bash
bash work/embedders/run_house_benchmarks.sh    # 8 modelos, vector, corte 0.55
bash work/embedders/run_house_calibration.sh   # umbrales y Qwen con 8 hilos
uv run --no-sync python work/embedders/summarize_house.py
```

Artefactos crudos en `.benchmarks/house-<modelo>-sqlite-<modo>-<corte>.jsonl` (los `-threads8` son
la corrida de Qwen con el presupuesto real de hilos). El corpus y los juicios viven en
`house_corpus.py`: cambiar una query ahí es cambiar el benchmark, así que va con el mismo cuidado
que el código.

## Diferencias con el corpus del fork

| | fork (`multilingual-retrieval-v2`) | casa (`vika-memoria-2026-11-30`) |
| --- | --- | --- |
| Notas | 17 sintéticas | 52 reales |
| Idiomas | 8, inglés al centro | castellano + inglés técnico + ruso residual |
| Queries | 23, mayormente mismo idioma | 28, con 6 cross y 4 negativas duras |
| MiniLM recall/MRR | 0.8947 / 0.8684 | 0.917 / 0.842 |
| MiniLM vacío @0.55 | 26% | 54% |
| Hybrid vs vector | hybrid mejora | hybrid empeora |

Moraleja: el corpus sintético sirve para comparar modelos, no para fijar umbrales ni para elegir
modo de búsqueda. Los dos números que importan para la casa —el corte y el modo— solo se pueden
medir con las notas de la casa.
