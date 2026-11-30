"""Turn the multilingual benchmark JSONL artifacts into the comparison table.

Each artifact holds one `multilingual-quality-*` record per slice plus one `multilingual-runtime`
record. This prints overall vector quality, the same-language / cross-language / negative slices,
and the runtime measurements, for every model/mode pair found in `.benchmarks/`.

Usage:  uv run --no-sync python work/embedders/summarize.py
"""

from __future__ import annotations

import json
from pathlib import Path

BENCH = Path(".benchmarks")
MODELS = (
    ("bge-small-en", "BGE small en"),
    ("multilingual-minilm", "Multilingual MiniLM"),
    ("multilingual-mpnet", "Multilingual MPNet"),
    ("multilingual-e5-large", "Multilingual E5 large"),
)
SLICES = ("overall", "same-language", "cross-language", "negative")


def load_artifact(model: str, mode: str) -> dict | None:
    path = BENCH / f"multilingual-{model}-sqlite-{mode}-0.55.jsonl"
    if not path.exists():
        return None
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    by_name = {record["benchmark"].removeprefix("multilingual-"): record for record in records}
    # A previous run without the real-embedder marker leaves a dead first block in the file;
    # the newest record for each benchmark name is the real one. Context comes from the last
    # record for the same reason: a stale block would carry the fake run's dimensions.
    quality = {
        name.removeprefix("quality-"): value["metrics"]
        for name, value in by_name.items()
        if name.startswith("quality-")
    }
    runtime = by_name.get("runtime", {}).get("metrics", {})
    context = records[-1]["context"]
    return {"quality": quality, "runtime": runtime, "context": context}


def mb(value: int | float | None) -> str:
    return "n/a" if value is None else f"{value / 1_000_000:.1f} MB"


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def main() -> None:
    print("## Calidad de recuperación (vector, corte 0.55)\n")
    print("| Modelo | recall@5 | MRR@10 | wrong top | FP negativas | vacío aceptado |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for model, label in MODELS:
        data = load_artifact(model, "vector")
        if not data:
            continue
        m = data["quality"]["overall"]
        print(
            f"| {label} | {pct(m['recall_at_5'])} | {pct(m['mrr_at_10'])} | "
            f"{pct(m['wrong_top_rate'])} | {pct(m['negative_false_positive_rate'])} | "
            f"{pct(m['accepted_empty_rate'])} |"
        )

    print("\n## Por rebanada (vector)\n")
    print("| Modelo | same-lang MRR | cross-lang recall@5 | cross-lang MRR | negativas FP |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for model, label in MODELS:
        data = load_artifact(model, "vector")
        if not data:
            continue
        q = data["quality"]
        same = q.get("same-language", {}).get("mrr_at_10")
        cross = q.get("cross-language", {})
        neg = q.get("negative", {}).get("negative_false_positive_rate")
        print(
            f"| {label} | {pct(same)} | {pct(cross.get('recall_at_5'))} | "
            f"{pct(cross.get('mrr_at_10'))} | {pct(neg)} |"
        )

    print("\n## Hybrid (FTS + vector, fusión de producción)\n")
    print("| Modelo | recall@5 | MRR@10 | wrong top | FP negativas |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for model, label in MODELS:
        data = load_artifact(model, "hybrid")
        if not data:
            continue
        m = data["quality"]["overall"]
        print(
            f"| {label} | {pct(m['recall_at_5'])} | {pct(m['mrr_at_10'])} | "
            f"{pct(m['wrong_top_rate'])} | {pct(m['negative_false_positive_rate'])} |"
        )

    print("\n## Costo de ejecución\n")
    print(
        "| Modelo | modo | dims | cold load | indexar 17 notas | notas/s | RSS tras load | "
        "pico RSS | cache HF | vector storage* | p50 ranking | p95 ranking |"
    )
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for model, label in MODELS:
        for mode in ("vector", "hybrid"):
            data = load_artifact(model, mode)
            if not data:
                continue
            r = data["runtime"]
            print(
                f"| {label} | {mode} | {data['context']['dimensions']} | "
                f"{r['cold_load_seconds']:.2f} s | {r['indexing_seconds']:.2f} s | "
                f"{r['documents_per_sec']:.2f} | {mb(r['rss_model_delta_bytes'])} | "
                f"{mb(r['peak_rss_bytes'])} | {mb(r['model_cache_bytes'])} | "
                f"{mb(r['vector_storage_bytes'])} | "
                f"{data['quality']['overall']['ranking_p50_ms']:.1f} ms | "
                f"{data['quality']['overall']['ranking_p95_ms']:.1f} ms |"
            )
    print(
        "\n\\* vector storage acá es payload bytes (LENGTH de columnas TEXT/BLOB, sin la vtab "
        "vec0 para no contar dos veces), no páginas de b-tree: el SQLite de Windows no trae dbstat."
    )


if __name__ == "__main__":
    main()
