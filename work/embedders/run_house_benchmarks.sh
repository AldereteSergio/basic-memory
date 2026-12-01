#!/usr/bin/env bash
# Benchmark de embedders sobre la memoria real de vika-memoria (castellano con algo de ruso/inglés).
#
# Cada modelo corre en su propio proceso pytest: el arnés mide cold load y RSS, y dos modelos ONNX
# en el mismo proceso contaminan las dos cosas. Backend sqlite (el pairing de la casa), modo vector
# y hybrid. Los modelos salen de `HOUSE_MODEL_CASES` en `house_probe.py`; todo el código de medición
# es el del fork, sin cambios.
#
# El timeout de pyproject es 120 s por test y 52 notas con un modelo de 1024 dims lo pasan: se lo
# sube con --timeout en vez de tocar la config del repo.
#
# Un modelo que no se puede bajar (p. ej. embeddinggemma, gated en Hugging Face) se registra como
# fallo y el script sigue: la matriz no se cae por un candidato.
set -uo pipefail

cd "$(dirname "$0")/../.." || exit 1
export PYTHONPATH="$(pwd -W)/work/embedders;$(pwd -W)/test-int"
export UV_PYTHON=3.12
export BASIC_MEMORY_ENV=test
export LOGFIRE_IGNORE_NO_CONFIG=1
export BASIC_MEMORY_MULTILINGUAL_BACKEND=sqlite

mkdir -p .benchmarks work/embedders

run_case() {
  local model="$1" mode="$2" threshold="$3"
  local artifact=".benchmarks/house-${model}-sqlite-${mode}-${threshold}.jsonl"
  local log="/tmp/house-${model}-${mode}-${threshold}.log"
  rm -f "$artifact"
  echo "=== $(date -u +%H:%M:%S) ${model} / ${mode} / ${threshold} ==="
  BASIC_MEMORY_MULTILINGUAL_MODEL="$model" \
  BASIC_MEMORY_MULTILINGUAL_RETRIEVAL_MODE="$mode" \
  BASIC_MEMORY_MULTILINGUAL_THRESHOLD="$threshold" \
  BASIC_MEMORY_BENCHMARK_OUTPUT="$artifact" \
    uv run --no-sync pytest -p house_probe -p pytest_mock -q --no-cov -o timeout=900 \
      test-int/semantic/test_multilingual_embedding_benchmark.py > "$log" 2>&1
  local status=$?
  if [ $status -ne 0 ] || [ ! -s "$artifact" ]; then
    echo "FALLÓ ${model}/${mode}/${threshold} (exit $status). Últimas líneas:"
    tail -12 "$log"
    return 1
  fi
  tail -1 "$log"
}

MODELS=(bge-small-en minilm mpnet e5-large qwen3-0.6b-q potion-128m jina-v3 gemma-300m)

# Modo vector para la selección: es el que compara modelos sin que la fusión léxica tape las
# diferencias. El hybrid (y la calibración de umbral) vive en run_house_calibration.sh.
for model in "${MODELS[@]}"; do
  run_case "$model" vector 0.55 || true
done

# Calibración de umbral: en las notas de la casa más de la mitad de las positivas cae debajo de
# 0.55 con los modelos multilingües, así que el corte hay que medirlo acá, no heredarlo.
for threshold in 0.45 0.35; do
  for model in minilm mpnet qwen3-0.6b-q; do
    run_case "$model" vector "$threshold" || true
  done
done

echo "=== $(date -u +%H:%M:%S) done ==="
