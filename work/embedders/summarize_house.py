"""Tablas del benchmark sobre el corpus de la casa (vika-memoria).

Lee `.benchmarks/house-*.jsonl` y arma, en markdown, la calidad por modelo y por rebanada, el
costo de ejecución y la calibración de umbral. No toca nada: solo lee artefactos.

Uso:  uv run --no-sync python work/embedders/summarize_house.py
"""

from __future__ import annotations

import json
from pathlib import Path

BENCH = Path(".benchmarks")
LABELS = {
    "bge-small-en": "BGE small en (baseline actual)",
    "minilm": "MiniLM multilingual",
    "mpnet": "MPNet multilingual",
    "e5-large": "E5 large",
    "qwen3-0.6b-q": "Qwen3-0.6B int8",
    "potion-128m": "potion multilingual 128M",
    "jina-v3": "Jina v3",
    "gemma-300m": "EmbeddingGemma 300M",
}
ORDER = list(LABELS)


def load(model: str, mode: str, threshold: str) -> dict | None:
    path = BENCH / f"house-{model}-sqlite-{mode}-{threshold}.jsonl"
    if not path.exists():
        return None
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    by_name = {record["benchmark"].removeprefix("multilingual-"): record for record in records}
    return {
        "quality": {
            name.removeprefix("quality-"): record["metrics"]
            for name, record in by_name.items()
            if name.startswith("quality-")
        },
        "runtime": by_name.get("runtime", {}).get("metrics", {}),
        "context": records[-1]["context"],
    }


def pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.3f}"


def mb(value: float | None) -> str:
    return "—" if value is None else f"{value / 1_000_000:.0f} MB"


def quality_table(mode: str = "vector", threshold: str = "0.55") -> None:
    print(f"## Calidad sobre vika-memoria (modo {mode}, corte {threshold})\n")
    print("| Modelo | recall@5 | MRR@10 | wrong top | FP negativas | vacío aceptado |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for model in ORDER:
        data = load(model, mode, threshold)
        if not data:
            continue
        m = data["quality"]["overall"]
        print(
            f"| {LABELS[model]} | {pct(m['recall_at_5'])} | {pct(m['mrr_at_10'])} | "
            f"{pct(m['wrong_top_rate'])} | {pct(m['negative_false_positive_rate'])} | "
            f"{pct(m['accepted_empty_rate'])} |"
        )


def slice_table(mode: str = "vector", threshold: str = "0.55") -> None:
    print(f"\n## Por rebanada (modo {mode}, corte {threshold})\n")
    print("| Modelo | mismo idioma MRR | cross MRR | ruso MRR | negativas FP |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for model in ORDER:
        data = load(model, mode, threshold)
        if not data:
            continue
        q = data["quality"]
        print(
            f"| {LABELS[model]} | {pct(q.get('same-language', {}).get('mrr_at_10'))} | "
            f"{pct(q.get('cross-language', {}).get('mrr_at_10'))} | "
            f"{pct(q.get('language-ru', {}).get('mrr_at_10'))} | "
            f"{pct(q.get('negative', {}).get('negative_false_positive_rate'))} |"
        )


def runtime_table(mode: str = "vector", threshold: str = "0.55") -> None:
    print(f"\n## Costo de ejecución (modo {mode}, corte {threshold})\n")
    print(
        "| Modelo | dims | cold load | indexar 52 notas | notas/s | RSS tras load | pico RSS | "
        "cache HF | storage* | p50 | p95 |"
    )
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for model in ORDER:
        data = load(model, mode, threshold)
        if not data:
            continue
        r = data["runtime"]
        overall = data["quality"]["overall"]
        print(
            f"| {LABELS[model]} | {data['context']['dimensions']} | "
            f"{r['cold_load_seconds']:.2f} s | {r['indexing_seconds']:.1f} s | "
            f"{r['documents_per_sec']:.2f} | {mb(r['rss_model_delta_bytes'])} | "
            f"{mb(r['peak_rss_bytes'])} | {mb(r['model_cache_bytes'])} | "
            f"{mb(r['vector_storage_bytes'])} | {overall['ranking_p50_ms']:.0f} ms | "
            f"{overall['ranking_p95_ms']:.0f} ms |"
        )
    print(
        "\n\\* storage es payload bytes (LENGTH de columnas TEXT/BLOB, sin la vtab vec0), "
        "no páginas de b-tree: el SQLite de Windows no trae dbstat."
    )


HYBRID_CASES = (("bge-small-en", "0.55"), ("minilm", "0.45"), ("gemma-300m", "0.40"))


def hybrid_table() -> None:
    print("\n## Hybrid frente a vector (mismos modelos, su corte calibrado)\n")
    print("| Modelo | modo | recall@5 | MRR@10 | vacío aceptado | FP negativas |")
    print("| --- | --- | ---: | ---: | ---: | ---: |")
    for model, threshold in HYBRID_CASES:
        for mode in ("vector", "hybrid"):
            data = load(model, mode, threshold)
            if not data:
                continue
            m = data["quality"]["overall"]
            print(
                f"| {LABELS[model]} | {mode} | {pct(m['recall_at_5'])} | "
                f"{pct(m['mrr_at_10'])} | {pct(m['accepted_empty_rate'])} | "
                f"{pct(m['negative_false_positive_rate'])} |"
            )


def threshold_table() -> None:
    print("\n## Calibración de umbral (vector)\n")
    print("| Modelo | corte | recall@5 | vacío aceptado | FP negativas |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for model in ORDER:
        for threshold in ("0.55", "0.45", "0.40", "0.35"):
            data = load(model, "vector", threshold)
            if not data:
                continue
            m = data["quality"]["overall"]
            print(
                f"| {LABELS[model]} | {threshold} | {pct(m['recall_at_5'])} | "
                f"{pct(m['accepted_empty_rate'])} | {pct(m['negative_false_positive_rate'])} |"
            )


if __name__ == "__main__":
    quality_table()
    slice_table()
    runtime_table()
    hybrid_table()
    threshold_table()
