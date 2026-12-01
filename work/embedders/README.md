# Embedders locales: benchmark en la PC de la casa

Fecha: 2026-11-30 · Rama: `feature/embedders-locales` · Backend: SQLite + sqlite-vec · Corpus:
`multilingual-retrieval-v2` (17 notas, 23 queries juzgadas) · Corte de producción: 0.55 · Host:
Windows 11, AMD64 (12 hilos lógicos), 23.9 GiB RAM, Python 3.12.10, FastEmbed 0.9.1.

Los cuatro modelos soportados por el arnés del fork, cada uno en su propio proceso pytest (el
propio arnés lo exige: dos modelos ONNX en el mismo proceso contaminan cold-load y RSS):
`bge-small-en` (baseline de producción), `multilingual-minilm`, `multilingual-mpnet` y
`multilingual-e5-large` (este último con sus prefijos `passage: ` / `query: ` en el contrato del
benchmark). Se midieron los dos modos: `vector` puro y `hybrid` (fusión FTS + vector, que es el
camino de búsqueda que la casa usa por default cuando sqlite-vec está disponible).

Este informe mide el corpus sintético del fork. La corrida sobre las notas reales de
`vika-memoria` está en `README-casa.md`, y es la que manda para elegir modelo, corte y modo.

Todo se corrió con el benchmark del repo, sin tocar `src/` ni `test-int/`. El parche externo
`windows_bench_probe.py` (ver "Dos hallazgos del arnés") aporta solo el marcador `real_embedder` y
un reemplazo de la métrica de almacenamiento.

## Calidad de recuperación (vector, corte 0.55)

| Modelo | recall@5 | MRR@10 | wrong top | FP negativas | vacío aceptado |
| --- | ---: | ---: | ---: | ---: | ---: |
| BGE small en | 0.8947 | 0.7684 | 0.3158 | 0.7500 | 0.0000 |
| Multilingual MiniLM | 0.8947 | 0.8684 | 0.1579 | 0.0000 | 0.2632 |
| Multilingual MPNet | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0.1053 |
| Multilingual E5 large | 0.9474 | 0.9474 | 0.0526 | 1.0000 | 0.0000 |

## Por rebanada (vector)

| Modelo | same-lang MRR | cross-lang recall@5 | cross-lang MRR | negativas FP |
| --- | ---: | ---: | ---: | ---: |
| BGE small en | 0.8333 | 0.8571 | 0.7762 | 0.7500 |
| Multilingual MiniLM | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| Multilingual MPNet | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| Multilingual E5 large | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Español y ruso: **una query cada uno** en el corpus, y los cuatro modelos dan recall@5 = 1.0 y
MRR = 1.0 en las slices `language-es` y `language-ru`. O sea: para el español de la casa, en este
corpus, no hay diferencia entre modelos. Lo que separa a los modelos es el cross-language (query
en un idioma, nota en otro) y el rechazo de queries fuera de dominio.

## Hybrid (FTS + vector, fusión de producción)

| Modelo | recall@5 | MRR@10 | wrong top | FP negativas |
| --- | ---: | ---: | ---: | ---: |
| BGE small en | 0.8421 | 0.7268 | 0.3684 | 0.7500 |
| Multilingual MiniLM | 0.8947 | 0.7895 | 0.3158 | 0.0000 |
| Multilingual MPNet | 1.0000 | 0.8947 | 0.2105 | 0.0000 |
| Multilingual E5 large | 0.8947 | 0.8377 | 0.2105 | 1.0000 |

## Costo de ejecución

| Modelo | modo | dims | cold load | indexar 17 notas | notas/s | RSS tras load | pico RSS | cache HF | vector storage* | p50 ranking | p95 ranking |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BGE small en | vector | 384 | 0.21 s | 2.68 s | 6.35 | 170.4 MB | 467.4 MB | 67.2 MB | 1.6 MB | 24.2 ms | 46.6 ms |
| BGE small en | hybrid | 384 | 0.18 s | 2.49 s | 6.82 | 172.9 MB | 467.6 MB | 67.2 MB | 1.6 MB | 26.7 ms | 50.3 ms |
| Multilingual MiniLM | vector | 384 | 0.96 s | 1.52 s | 11.18 | 554.4 MB | 848.5 MB | 252.1 MB | 1.6 MB | 27.3 ms | 32.4 ms |
| Multilingual MiniLM | hybrid | 384 | 1.01 s | 1.42 s | 11.95 | 647.4 MB | 926.1 MB | 252.1 MB | 1.6 MB | 25.0 ms | 31.6 ms |
| Multilingual MPNet | vector | 768 | 1.95 s | 4.94 s | 3.44 | 1484.7 MB | 2146.8 MB | 1127.1 MB | 3.2 MB | 61.6 ms | 70.9 ms |
| Multilingual MPNet | hybrid | 768 | 1.90 s | 4.78 s | 3.56 | 1381.1 MB | 2147.0 MB | 1127.1 MB | 3.2 MB | 67.3 ms | 84.0 ms |
| Multilingual E5 large | vector | 1024 | 2.31 s | 15.21 s | 1.12 | 1584.1 MB | 1859.7 MB | 2253.0 MB | 4.2 MB | 175.4 ms | 229.1 ms |
| Multilingual E5 large | hybrid | 1024 | 2.18 s | 14.55 s | 1.17 | 1583.3 MB | 1859.6 MB | 2253.0 MB | 4.2 MB | 177.3 ms | 224.4 ms |

\* `vector storage` acá es *payload bytes*: suma de `LENGTH()` sobre columnas TEXT/BLOB de las
tablas de vectores y sus shadow tables, excluyendo la virtual table `vec0` (leerla cuenta los
mismos bytes dos veces). Es una métrica distinta de la del doc, que usa `pgsize` por página de
b-tree vía `dbstat` — la virtual table que el SQLite de CPython en Windows no trae (hallazgo 2).
No son comparables y no se mezclan en ninguna conclusión. Orden de magnitud: 1.6 MB para 384
dims, 3.2 MB para 768, 4.2 MB para 1024 con 17 notas.

`cold load` es el costo por proceso de cargar el modelo ya materializado en el cache. La primera
carga de cada modelo *nunca antes descargado* suma la descarga: MiniLM ~14 s (220 MB), MPNet ~49 s
(1.1 GB), E5 large ~66 s (2.2 GB). BGE arrancó caliente (ya estaba en el cache) en 0.2 s.

## Umbral de similitud: no es portable entre modelos

| Modelo | corte | recall@5 | vacío aceptado | FP negativas |
| --- | ---: | ---: | ---: | ---: |
| BGE small en | 0.55 | 0.8947 | 0.0000 | 0.7500 |
| MiniLM | 0.55 | 0.8947 | 0.2632 | 0.0000 |
| MiniLM | 0.50 | 0.8947 | 0.1579 | 0.0000 |
| MiniLM | 0.45 | 0.8947 | 0.1053 | 0.0000 |
| E5 large | 0.55 | 0.9474 | 0.0000 | 1.0000 |
| E5 large | 0.80 | 0.9474 | 0.0526 | 0.0000 |
| E5 large | 0.85 | 0.9474 | 0.4737 | 0.0000 |

Lerdo pero claro: el 0.55 de BGE no significa lo mismo en otro modelo. MiniLM puntúa más bajo
—con 0.55 deja afuera el 26% de las queries positivas juzgadas— y E5 puntúa altísimo —con 0.55
acepta todas las negativas, o sea devuelve basura siempre— y recién cerca de 0.80 se comporta. Si
algún día se adopta un modelo distinto, el corte va en el mismo commit; heredar 0.55 a ciegas es
elegir el peor de los dos mundos.

## Diferencias contra los números del doc

El doc (`docs/multilingual-embedding-benchmark.md`) se midió el 2026-08-30 en Apple Silicon de 8
CPUs y 16 GiB, FastEmbed 0.8.0. Acá, Windows/AMD con FastEmbed 0.9.1:

- **Calidad: idéntica, al dígito.** BGE 0.8947 / 0.7684 / 0.3158 / 0.7500 y MiniLM 0.8947 /
  0.8684 / 0.1579 / 0.0000 coinciden exactamente con la tabla del doc. La calidad es del modelo,
  no de la máquina; que cierre al dígito es la mejor señal de que el arnés quedó bien parado, y es
  el control de sanidad de toda la corrida.
- **Indexado: mismo orden.** MiniLM 1.42–1.52 s acá vs 1.49 s en el doc; BGE 2.49–2.68 s vs
  2.47 s.
- **Cold load: mismo orden una vez descargado.** MiniLM 0.96–1.01 s vs 0.76 s; BGE 0.18–0.21 s vs
  0.25 s.
- **RSS: más bajo acá, pero no comparable en absoluto.** MiniLM 554–647 MB vs 670.9 MB; BGE
  170–173 MB vs 221 MB. psutil en Windows mide *working set* sin las páginas compartidas del ONNX
  runtime, así que el número absoluto no es el mismo que en macOS; lo que sí se sostiene es el
  orden entre modelos, y ahí MiniLM queda en ~3.5x BGE en ambos lados.
- **Cache HF: casi igual, no igual.** MiniLM 252,141,082 bytes acá vs 252,141,023 del doc (59
  bytes de diferencia, redondeos del filesystem); BGE 67,181,135 vs 67,179,926 (1,209 bytes).
  Prácticamente el mismo artefacto, pero no es "idéntico".
- **Vector storage: no comparable** (payload vs `pgsize` por página, ver arriba).
- Los dos modelos grandes no están en el doc (MPNet y E5 no se corrieron allá), así que esas
  columnas son evidencia nueva, no una diferencia.

## Recomendación

**MiniLM como modelo de la casa, con el corte bajado a 0.50.** Es el que más mejora por MB:

- misma dimensión (384) que BGE, o sea cero migración de esquema, cero tabla nueva;
- MRR 0.868 vs 0.768 de BGE y el *wrong top* cae a la mitad (0.158 vs 0.316);
- **mata los falsos positivos en queries fuera de dominio** (0.0 vs 0.75): hoy, con BGE, tres de
  cuatro consultas que no tienen nada que ver con las notas devuelven algo con score ≥ 0.55. Para
  una memoria que se consulta todo el día, eso es ruido puro entrando al contexto del modelo;
- cross-language pasa de 0.857/0.776 a 1.0/1.0, que es justo lo que necesita una casa que escribe
  en castellano y guarda documentación en inglés;
- costo: 554–647 MB de RSS y ~1 s de carga por proceso. Con 23.9 GiB de RAM y 12 hilos es nada.

Con 0.55 MiniLM deja vacías 5 de 19 positivas juzgadas. A 0.50 esas bajan a 3 sin ningún falso
positivo nuevo. Por eso la adopción es el par (modelo, corte), no solo el modelo.

**MPNet es el plan B, no el default.** Es el único con calidad perfecta en este corpus
(recall/MRR 1.0, cero FP, y hasta recupera el chunk de la nota larga que los otros pierden), pero
cuesta 1.38–1.48 GB de RSS, más del doble de latencia (p50 62–67 ms vs 25–27 ms de MiniLM), 3x
menos notas/s y 768 dimensiones — o sea rehacer la tabla de vectores y duplicar el almacenamiento.
Se justifica solo si un corpus más grande y más parecido al de la casa muestra que MiniLM pierde
donde importa.

**E5 large queda descartado** para esta PC: 2.25 GB de cache, ~1.58 GB de RSS, ~175 ms de p50 y
necesita un umbral propio en 0.80. Calidad apenas por encima de MiniLM con 4x el costo.

Una advertencia honesta, para no vender humo: el corpus tiene 17 notas y 23 queries, con una sola
query en español y otra en ruso. La evidencia de calidad es direccional, como dice el propio doc.
Antes de cambiar el default de la casa hay que repetir la comparación BGE vs MiniLM sobre
`vika-memoria` (las notas reales, en castellano) y mirar si el ranking mejora en consultas que
nosotros hacemos de verdad. Eso es un paso aparte y no está en este trabajo.

## Dos hallazgos del arnés (importantes, y no son del modelo)

1. **El benchmark mide embeddings falsos si se lo corre como está documentado.** El 2026-10-08
   entró en `test-int/conftest.py` un fixture autouse (`_fake_embeddings`) que reemplaza
   `embed_documents`/`embed_query` de `FastEmbedEmbeddingProvider` por un hash SHA-256 en todo test
   que no esté marcado `semantic` o `real_embedder`. El test del benchmark está marcado
   `asyncio` + `benchmark`, no `real_embedder`. Resultado: `just benchmark-multilingual ...` corre
   sin cargar ningún modelo y reporta recall 0.21 / MRR 0.16 / wrong-top 0.95 como si BGE fuera
   pésimo (lo vi pasar en la primera corrida: 2 s de proceso, `cold_load_seconds` = 0.0002,
   +24 KB de RSS). No es un problema de esta PC: le pasa a cualquiera que siga la receta del doc.
   Arreglo de una línea: `pytestmark = pytest.mark.real_embedder` en
   `test-int/semantic/test_multilingual_embedding_benchmark.py`. Acá lo resolvió el plugin externo
   para no tocar el repo antes de la revisión.
2. **La métrica de almacenamiento no funciona en Windows.** `vector_storage_size_bytes` consulta
   `dbstat`, y el SQLite que embebe CPython en Windows se compila sin
   `SQLITE_ENABLE_DBSTAT_VTAB`: la corrida explota *después* de medir calidad y runtime, y el
   artefacto JSONL nunca se escribe. El plugin externo reemplaza solo esa función por un conteo de
   payload bytes y lo deja documentado; el repo sigue intacto. Si se promueve un fallback al repo,
   tiene que excluir la virtual table `vec0` del conteo (leerla suma a través de sus shadow
   tables, que se cuentan aparte: sin excluirla cada vector se cuenta dos veces).

Los dos merecen un issue con su PR chico. No los arreglé acá porque el encargo era selección de
modelo, no integración.

## Cómo se reproduce

```bash
bash work/embedders/run_benchmarks.sh      # 4 modelos x vector/hybrid a 0.55 + calibración de umbral
uv run --no-sync python work/embedders/summarize.py
```

El script borra el artefacto antes de cada corrida, aborta si una corrida falla (no se traga un
error en un `tail`) y deja un log por caso en `/tmp/bench-*.log`. Artefactos crudos:
`.benchmarks/multilingual-<modelo>-sqlite-<modo>-<corte>.jsonl` (incluye las corridas de
calibración en 0.50, 0.45, 0.80 y 0.85). Los 204 registros consolidados, sin las observaciones por
query, están en `work/embedders/metrics.jsonl`.
