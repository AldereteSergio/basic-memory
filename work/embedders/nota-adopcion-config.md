# Adoptar MiniLM sin romper nada: qué tocar en la config de basic-memory

> El corte de esta nota es el medido sobre la memoria real (`README-casa.md`): 0.45. El 0.50 que
> dio el corpus sintético del fork queda como referencia, no como valor a usar.

Complemento de `work/embedders/README.md`. Asume que la decisión es cambiar de `bge-small-en-v1.5`
a `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. Son dos valores y un reindex.

## Los valores

| Setting | Antes | Después | Por qué |
| --- | --- | --- | --- |
| `semantic_embedding_model` | `bge-small-en-v1.5` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | el modelo elegido |
| `semantic_min_similarity` | `0.55` | `0.45` | con 0.55 MiniLM deja vacías 13 de 24 positivas en las notas reales; a 0.45 el vacío baja a 21% y sigue sin ningún falso positivo (a 0.40 ya se cuela una negativa). Ver `README-casa.md` |
| `semantic_embedding_dimensions` | (unset) | (unset) | MiniLM es 384 como BGE; dejarlo sin setear hace que el provider ponga su default, y si alguien lo tenía en 384 explícito tampoco pasa nada |
| `semantic_embedding_document_prefix` | (unset) | (unset) | MiniLM no usa prefijos; los de E5 (`passage:`/`query:`) romperían la igualdad con los vectores viejos |
| `semantic_embedding_query_prefix` | (unset) | (unset) | idem |
| `semantic_embedding_cache_dir` | (unset) | (unset) | el default `~/.basic-memory/fastembed_cache` ya tiene el modelo bajado |
| `default_search_type` | (unset → hybrid) | `vector` | sobre la memoria real, hybrid baja el recall y devuelve falsos positivos en consultas fuera de tema; ver `README-casa.md` |

Ojo con el nombre: `semantic_embedding_model` viaja tal cual a FastEmbed, que resuelve por
catálogo. `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` es la cadena completa que
el benchmark usa; `multilingual-minilm` es solo la clave corta del arnés y no vale como valor de
config.

## Los comandos

```bash
bm config set semantic_embedding_model sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
bm config set semantic_min_similarity 0.45
bm config set default_search_type vector
bm config get semantic_embedding_model          # confirmar valor y fuente (file, no env)
bm doctor                                        # debería quedar en OK antes de reindexar
bm reindex --embeddings                          # re-embebe todo con el modelo nuevo
bm doctor
```

Si algo falla, la vuelta atrás es simétrica: los dos `bm config set` a los valores viejos
(`bge-small-en-v1.5`, `0.55`) y otro `bm reindex --embeddings`. Los vectores viejos no se
mezclan con los nuevos en ningún momento (el filtro de búsqueda exige `embedding_model` igual a la
identidad actual), así que una config a medio cambiar no devuelve resultados incoherentes: solo
devuelve menos o nada hasta que el reindex termina.

## Qué pasa con lo que ya está indexado

Cada chunk del manifiesto guarda `embedding_model`. Al cambiar el modelo, la identidad deja de
coincidir y el sync:

1. ignora esos chunks en la búsqueda (no los rankea),
2. en el próximo sync los marca `pending` con la identidad nueva y los re-embebe *in place* (el
   `UPDATE` de `semantic_vector_sync.py` conserva la fila; solo se borra si el chunk dejó de
   existir en el source).

O sea que no hay migración de esquema (MiniLM y BGE son 384), no hay que borrar la base y no hace
falta `bm db reset`. Con `bm reindex --embeddings` el trabajo es explícito y termina antes de
volver a confiar en la búsqueda semántica; sin él, el re-embebido ocurre igual pero a medida que el
watcher toca notas, así que durante un rato la mitad de la memoria no es buscable por vector.

Costo medido en este benchmark: MiniLM indexa 11 notas/s en esta PC contra 6.5 de BGE. Una memoria
de ~600 notas se re-embebe en menos de un minuto.

## Variables de entorno (si se configuran así en vez de config.json)

```bash
BASIC_MEMORY_SEMANTIC_EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
BASIC_MEMORY_SEMANTIC_MIN_SIMILARITY=0.45
```

Si la env var está seteada, gana sobre `config.json` y `bm config get` lo avisa en amarillo. Hay
que cambiarla **y** reiniciar el proceso MCP: el provider se cachea por proceso, así que un server
levantado con el modelo viejo sigue embebiendo con el viejo hasta que se lo reinicia.

## Un detalle de tooling

`bm doctor` valida la coherencia del índice, pero no te va a decir "tu cache tiene el modelo
viejo, borralo". Los modelos viejos quedan en `~/.basic-memory/fastembed_cache` (BGE 67 MB, MPNet
1.1 GB si probaste — los de la matriz de benchmark). Limpiar el cache no es requisito para
adoptar; si se quiere recuperar disco, se borran los `models--*` que no se usan y FastEmbed los
re-baja si alguna vez vuelven a hacer falta.
