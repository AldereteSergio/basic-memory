"""Plugin de pytest para correr el benchmark del fork sobre el corpus real de vika-memoria.

Aporta cuatro cosas, todas fuera del repo (`src/` y `test-int/` quedan intactos):

1. el marcador `real_embedder`, porque `test-int/conftest.py` cambia los embeddings del modelo por
   un hash SHA-256 en todo test sin ese marcador (y el benchmark no lo lleva);
2. el reemplazo de `vector_storage_size_bytes`, porque el SQLite de CPython en Windows no trae
   `dbstat` y la corrida muere antes de escribir el artefacto;
3. el corpus: reemplaza `MULTILINGUAL_CORPUS` por el de `house_corpus.py` (las 52 notas reales de
   vika-memoria con sus juicios);
4. los modelos: agrega al arnés los candidatos que interesan a la casa, leyendo dims, repo HF,
   archivo ONNX y licencia del catálogo de FastEmbed 0.9.1 en vez de hardcodearlos.

Uso (desde la raíz del repo):

    PYTHONPATH="$(pwd -W)/work/embedders;$(pwd -W)/test-int" \
    BASIC_MEMORY_MULTILINGUAL_MODEL=qwen3-0.6b-q ... \
    uv run --no-sync pytest -p house_probe -p pytest_mock -q --no-cov \
      test-int/semantic/test_multilingual_embedding_benchmark.py
"""

from __future__ import annotations

import os
import sys

import pytest

from windows_bench_probe import _payload_vector_storage_size_bytes

# Clave corta -> (nombre en el catálogo de FastEmbed, prefijo de documento, prefijo de query).
HOUSE_MODEL_CASES: tuple[tuple[str, str, str | None, str | None], ...] = (
    ("bge-small-en", "BAAI/bge-small-en-v1.5", None, None),
    ("minilm", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", None, None),
    ("mpnet", "sentence-transformers/paraphrase-multilingual-mpnet-base-v2", None, None),
    ("e5-large", "intfloat/multilingual-e5-large", "passage: ", "query: "),
    (
        "qwen3-0.6b-q",
        "Qwen/Qwen3-Embedding-0.6B-Q",
        None,
        "Instruct: Given a search query, retrieve relevant notes from a personal knowledge base\n"
        "Query: ",
    ),
    ("potion-128m", "minishlab/potion-multilingual-128M", None, None),
    ("jina-v3", "jinaai/jina-embeddings-v3", None, None),
    (
        "gemma-300m",
        "google/embeddinggemma-300m",
        "title: none | text: ",
        "task: search result | query: ",
    ),
)


def _case_from_catalog(entry: tuple[str, str, str | None, str | None]):
    """Build an EmbeddingModelCase from FastEmbed's own catalog entry."""
    from fastembed import TextEmbedding

    from semantic.multilingual_benchmark import EmbeddingModelCase

    key, model_name, document_prefix, query_prefix = entry
    description = next(
        (model for model in TextEmbedding._list_supported_models() if model.model == model_name),
        None,
    )
    if description is None:
        raise LookupError(f"{model_name} is not in this FastEmbed catalog")
    return EmbeddingModelCase(
        key=key,
        model_name=model_name,
        dimensions=description.dim,
        cache_repository=description.sources.hf,
        model_file=description.model_file,
        catalog_size_gb=description.size_in_GB,
        license=description.license,
        document_prefix=document_prefix,
        query_prefix=query_prefix,
    )


def pytest_collection_modifyitems(session, config, items):
    import semantic.multilingual_benchmark as benchmark_module
    import semantic.multilingual_corpus as corpus_module

    import house_corpus

    # 1. Medir el modelo de verdad, no el hash del fixture autouse.
    for item in items:
        if item.name.startswith("test_multilingual_embedding_benchmark"):
            item.add_marker(pytest.mark.real_embedder)

    # 2. La métrica de storage que Windows puede calcular.
    benchmark_module.vector_storage_size_bytes = _payload_vector_storage_size_bytes

    # 3. El corpus de la casa.
    corpus = house_corpus.build_corpus()
    corpus_module.MULTILINGUAL_CORPUS = corpus
    test_module = sys.modules.get("semantic.test_multilingual_embedding_benchmark")
    if test_module is None:
        raise RuntimeError("house_probe: the benchmark test module is not imported; cannot swap corpus")
    test_module.MULTILINGUAL_CORPUS = corpus
    test_module.vector_storage_size_bytes = _payload_vector_storage_size_bytes
    if test_module.MULTILINGUAL_CORPUS is not corpus:
        raise RuntimeError("house_probe: corpus swap did not take on the benchmark test module")

    # 4. Los modelos candidatos, con su contrato de prefijos.
    cases = tuple(_case_from_catalog(entry) for entry in HOUSE_MODEL_CASES)
    by_key = {case.key: case for case in cases}
    benchmark_module.FASTEMBED_MODEL_CASES = cases

    def embedding_model_case(key: str):
        if key in by_key:
            return by_key[key]
        raise ValueError(f"Unknown house benchmark model {key!r}; choose one of: {sorted(by_key)}")

    benchmark_module.embedding_model_case = embedding_model_case
    test_module.embedding_model_case = embedding_model_case

    # 5. Hilos de ONNX a pedido. El arnés fija threads=1 para que las corridas sean comparables
    #    entre máquinas; con la casa alcanza para modelos de 384 dims, pero Qwen3 0.6B tarda 13
    #    minutos por corrida así. HOUSE_BENCH_THREADS=8 mide el costo con el presupuesto real de la
    #    PC (el factory usa min(8, cpus-2) cuando la config no lo fija).
    threads = os.getenv("HOUSE_BENCH_THREADS")
    if threads:
        original_config = benchmark_module.embedding_benchmark_config

        def config_with_threads(*args, **kwargs):
            benchmark_config = original_config(*args, **kwargs)
            benchmark_config.semantic_embedding_threads = int(threads)
            return benchmark_config

        benchmark_module.embedding_benchmark_config = config_with_threads
        if test_module is not None:
            test_module.embedding_benchmark_config = config_with_threads

    patched_modules = []
    for name, module in list(sys.modules.items()):
        if not name.startswith("semantic.test_multilingual"):
            continue
        if hasattr(module, "vector_storage_size_bytes"):
            module.vector_storage_size_bytes = _payload_vector_storage_size_bytes
            patched_modules.append(name)
        if hasattr(module, "embedding_model_case"):
            module.embedding_model_case = embedding_model_case

    print(
        f"[house_probe] patched={patched_modules} "
        f"corpus={corpus.version} docs={len(corpus.documents)} "
        f"queries={len(corpus.queries)} models={sorted(by_key)}",
        file=sys.stderr,
    )
