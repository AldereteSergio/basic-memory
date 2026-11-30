"""Out-of-tree pytest plugin: one measurement only, and only on Windows.

Why this exists
---------------
`test-int/semantic/multilingual_benchmark.py::vector_storage_size_bytes` asks SQLite for
`SELECT ... FROM dbstat`, the virtual table that reports physical page usage per object.
CPython's Windows builds ship SQLite without `SQLITE_ENABLE_DBSTAT_VTAB`, so on this PC the
benchmark aborts right after quality and runtime are measured and the JSONL artifact is never
written.

What this does
--------------
It replaces `vector_storage_size_bytes` with a payload-byte fallback: the summed LENGTH() of every
declared TEXT/BLOB column in the vector tables and their sqlite-vec shadow tables, skipping the
vec0 virtual table itself (reading it goes through those shadow tables, so counting both would
double every vector). That is not the same metric the doc reports (pgsize per b-tree page), so any
number produced here is labelled `storage_metric = "payload_bytes"` in the report and never
compared head-to-head with dbstat values.

Everything else — corpus, queries, ranking, thresholds, latencies, RSS, cold load, cache bytes —
runs through the repository benchmark untouched. Nothing under `src/` or `test-int/` is modified.

Usage
-----
    PYTHONPATH="$(pwd -W)/work/embedders" uv run pytest -p windows_bench_probe ... \
        test-int/semantic/test_multilingual_embedding_benchmark.py

It patches every imported `semantic.*multilingual*` module that holds the function, which covers
`test_multilingual_benchmark_contract.py` too if that one is ever collected.
"""

from __future__ import annotations

import sys

STORAGE_METRIC = "payload_bytes"
_VECTOR_TABLE_PREFIXES = (
    "search_vector_chunks",
    "search_vector_embeddings",
)


_TEXTUAL_DECLARED_TYPES = ("CHAR", "CLOB", "TEXT", "BLOB")


async def _vector_payload_bytes(connection) -> int:
    from sqlalchemy import text

    rows = (
        await connection.execute(
            text("SELECT name, COALESCE(sql, '') FROM sqlite_schema WHERE type = 'table'")
        )
    ).all()
    total = 0
    for name, definition in rows:
        lowered = str(name).lower()
        if not lowered.startswith(_VECTOR_TABLE_PREFIXES):
            continue
        # A vec0 virtual table reads *through* its shadow tables: summing both would count
        # every vector twice. The shadow tables (v_*) are ordinary tables and land here on
        # their own, which is what we want to measure.
        if "VIRTUAL TABLE" in str(definition).upper():
            continue
        columns = (await connection.execute(text(f'PRAGMA table_info("{name}")'))).fetchall()
        for column in columns:
            column_name = str(column[1])
            declared_type = str(column[2] or "").upper()
            if not any(token in declared_type for token in _TEXTUAL_DECLARED_TYPES):
                continue
            try:
                row = (
                    await connection.execute(
                        text(f'SELECT COALESCE(SUM(LENGTH("{column_name}")), 0) FROM "{name}"')
                    )
                ).scalar_one()
            except Exception:  # pragma: no cover - defensive, exotic column types
                continue
            total += int(row or 0)
    return total


async def _payload_vector_storage_size_bytes(
    engine, storage_case, *, milvus_storage_directory=None
):
    from basic_memory.config import DatabaseBackend

    if storage_case.database_backend is not DatabaseBackend.SQLITE:
        from semantic.multilingual_benchmark import vector_storage_size_bytes as original

        return await original(
            engine, storage_case, milvus_storage_directory=milvus_storage_directory
        )

    async with engine.connect() as connection:
        return await _vector_payload_bytes(connection)


def pytest_collection_modifyitems(session, config, items):
    """Patch after collection so the benchmark modules are already imported.

    Also flags the benchmark item with ``real_embedder``: ``test-int/conftest.py`` swaps
    FastEmbed's embed methods for a SHA-256 stub on every test that is not marked
    ``semantic``/``real_embedder``, and the multilingual benchmark carries neither marker. Without
    this, the documented ``just benchmark-multilingual`` recipe measures hash vectors, not the
    model.
    """
    import pytest

    for item in items:
        if item.name.startswith("test_multilingual_embedding_benchmark"):
            item.add_marker(pytest.mark.real_embedder)

    patched: list[str] = []
    for module_name, module in list(sys.modules.items()):
        if module is None or not getattr(module, "__name__", None):
            continue
        if module_name == "semantic.multilingual_benchmark" or module_name.startswith(
            "semantic.test_multilingual"
        ):
            if hasattr(module, "vector_storage_size_bytes"):
                module.vector_storage_size_bytes = _payload_vector_storage_size_bytes
                patched.append(module_name)

    print(
        f"[windows_bench_probe] SQLite storage metric -> {STORAGE_METRIC!r} "
        f"(dbstat unavailable on this SQLite build); patched={patched}",
        file=sys.stderr,
    )
