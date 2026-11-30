#!/usr/bin/env bash
# Run the multilingual embedding benchmark for the four supported models on this PC.
#
# One model per pytest process, as the benchmark requires: loading two ONNX models in the same
# process contaminates cold-load and RSS readings. Storage backend is sqlite (the pairing this PC
# actually runs); vector and hybrid modes are both measured because the house search path fuses
# FTS with vectors. The threshold calibration at the end is what makes the cutoff recommendation
# reproducible.
#
# `-p windows_bench_probe` supplies the two things this machine needs and the repo does not:
#   * the `real_embedder` marker, so test-int/conftest.py stops swapping in the SHA-256 stub;
#   * a storage metric that works without SQLite's dbstat virtual table (absent on Windows).
set -euo pipefail

cd "$(dirname "$0")/../.." || exit 1
# pwd -W prints the Windows form (F:/...), which is what a Windows Python accepts on PYTHONPATH.
export PYTHONPATH="$(pwd -W)/work/embedders"
export UV_PYTHON=3.12
export BASIC_MEMORY_ENV=test
export LOGFIRE_IGNORE_NO_CONFIG=1
export BASIC_MEMORY_MULTILINGUAL_BACKEND=sqlite
export BASIC_MEMORY_MULTILINGUAL_RETRIEVAL_MODE=vector

mkdir -p .benchmarks work/embedders

run_case() {
  local model="$1" mode="$2" threshold="$3"
  local artifact=".benchmarks/multilingual-${model}-sqlite-${mode}-${threshold}.jsonl"
  rm -f "$artifact"
  echo "=== $(date -u +%H:%M:%S) ${model} / ${mode} / ${threshold} ==="
  if ! BASIC_MEMORY_MULTILINGUAL_MODEL="$model" \
       BASIC_MEMORY_MULTILINGUAL_RETRIEVAL_MODE="$mode" \
       BASIC_MEMORY_MULTILINGUAL_THRESHOLD="$threshold" \
       BASIC_MEMORY_BENCHMARK_OUTPUT="$artifact" \
       uv run --no-sync pytest -p windows_bench_probe -p pytest_mock -q --no-cov \
         test-int/semantic/test_multilingual_embedding_benchmark.py > /tmp/bench-"$model"-"$mode"-"$threshold".log 2>&1; then
    echo "FALLÓ: ${model}/${mode}/${threshold}. Últimas líneas:"
    tail -20 /tmp/bench-"$model"-"$mode"-"$threshold".log
    exit 1
  fi
  tail -1 /tmp/bench-"$model"-"$mode"-"$threshold".log
}

for model in bge-small-en multilingual-minilm multilingual-mpnet multilingual-e5-large; do
  for mode in vector hybrid; do
    run_case "$model" "$mode" 0.55
  done
done

# Threshold calibration: MiniLM sits low on cosine, E5 sits high, so neither inherits BGE's 0.55.
run_case multilingual-minilm vector 0.50
run_case multilingual-minilm vector 0.45
run_case multilingual-e5-large vector 0.80
run_case multilingual-e5-large vector 0.85

echo "=== $(date -u +%H:%M:%S) done ==="
