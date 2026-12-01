#!/usr/bin/env bash
# Segunda mitad de la matriz del corpus de la casa: calibración de umbral, hybrid y Qwen con hilos
# reales. Reproduce todas las tablas de `README-casa.md` que no salen de run_house_benchmarks.sh.
#
# Qwen3-0.6B int8 con threads=1 tarda 13 minutos por corrida (el arnés fija 1 hilo para que las
# mediciones sean comparables entre máquinas); acá se corre con HOUSE_BENCH_THREADS=8, el
# presupuesto que el factory usa en producción cuando la config no lo fija. Sus artefactos llevan
# el sufijo `-threads8` para no pisar la corrida comparable a 1 hilo.
set -uo pipefail

cd "$(dirname "$0")/../.." || exit 1
export PYTHONPATH="$(pwd -W)/work/embedders;$(pwd -W)/test-int"
export UV_PYTHON=3.12
export BASIC_MEMORY_ENV=test
export LOGFIRE_IGNORE_NO_CONFIG=1
export BASIC_MEMORY_MULTILINGUAL_BACKEND=sqlite

run_case() {
  local model="$1" mode="$2" threshold="$3" suffix="${4:-}" threads="${5:-}"
  local artifact=".benchmarks/house-${model}-sqlite-${mode}-${threshold}${suffix}.jsonl"
  local log="/tmp/house-${model}-${mode}-${threshold}${suffix}.log"
  rm -f "$artifact"
  echo "=== $(date -u +%H:%M:%S) ${model} / ${mode} / ${threshold} threads=${threads:-default} ==="
  HOUSE_BENCH_THREADS="$threads" \
  BASIC_MEMORY_MULTILINGUAL_MODEL="$model" \
  BASIC_MEMORY_MULTILINGUAL_RETRIEVAL_MODE="$mode" \
  BASIC_MEMORY_MULTILINGUAL_THRESHOLD="$threshold" \
  BASIC_MEMORY_BENCHMARK_OUTPUT="$artifact" \
    uv run --no-sync pytest -p house_probe -p pytest_mock -q --no-cov -o timeout=900 \
      test-int/semantic/test_multilingual_embedding_benchmark.py > "$log" 2>&1
  if [ ! -s "$artifact" ]; then
    echo "FALLÓ ${model}/${mode}/${threshold}${suffix}"; tail -8 "$log"; return 1
  fi
  tail -1 "$log"
}

# Calibración de umbral de los dos candidatos y del modelo rápido.
run_case minilm vector 0.45 || true
run_case minilm vector 0.40 || true
run_case minilm vector 0.35 || true
run_case mpnet vector 0.45 || true
run_case mpnet vector 0.35 || true
run_case gemma-300m vector 0.45 || true
run_case gemma-300m vector 0.40 || true
run_case gemma-300m vector 0.35 || true
run_case potion-128m vector 0.45 || true
run_case potion-128m vector 0.35 || true

# Hybrid con el corte calibrado de cada uno: mide si la fusión léxica ayuda o estorba.
run_case bge-small-en hybrid 0.55 || true
run_case minilm hybrid 0.45 || true
run_case gemma-300m hybrid 0.40 || true

# Qwen3 con el presupuesto real de hilos. 0.45 quedó medido; 0.35 no se corrió todavía (cada
# corrida son ~5 minutos y no cambia la decisión: Qwen ya está descartado por latencia).
run_case qwen3-0.6b-q vector 0.55 "-threads8" 8 || true
run_case qwen3-0.6b-q vector 0.45 "-threads8" 8 || true

echo "=== $(date -u +%H:%M:%S) done ==="
