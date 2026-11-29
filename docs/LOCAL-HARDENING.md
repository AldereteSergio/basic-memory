# Local hardening (build local-only)

Este fork recorta Basic Memory a un uso **estrictamente local**: sin phone-home, sin
auto-actualización, sin providers remotos de embeddings y sin telemetría. La idea es
mantener el comportamiento del producto y eliminar la superficie de red.

Branch: `local-hardening` sobre `main` (`27ac74c3`).

## Qué se sacó y por qué

### 1. Analytics CLI (Umami) — commit `b3493a4d`

`src/basic_memory/cli/analytics.py` mandaba eventos a `api-gateway.umami.dev`
(Umami Cloud, SaaS de terceros) con un site ID embebido. El commit `79db876b`
("hardcode Umami analytics defaults for FOSS usage tracking") los encendió **por
defecto**, y `7d2012a8` falsificó el User-Agent para esquivar el bot detection de
Umami.

- Se borró el módulo y sus 5 call sites (promo + login/promo de cloud).
- Los eventos sólo medían el embudo CLI→Cloud: nada de producto, nada de notas.

### 2. Auto-update — commit `40dc3b3b`

`auto_update: True` por defecto: al cerrar cada comando y al arrancar el MCP en
stdio corría `uv tool upgrade` / `brew upgrade` solo.

- Se borraron `auto_update.py`, el comando `bm update` y ambos call sites.
- Se quitaron `auto_update`, `update_check_interval`, `auto_update_last_checked_at`.
- Contexto upstream: #2000 (reportes falsos de "actualizado" con pin),
  #2164 (minor releases rompiendo allowlists de tools), #2177
  (`--prerelease=allow` metiendo protobuf/redis/sqlite-vec pre-release).

### 3. Embeddings locales únicamente — commit `6c860808`

Con `semantic_embedding_provider=openai|litellm` el texto de las notas salía a un
`api_base` externo (`client.embeddings.create(input=batch)`); ídem el reranker.

- Se borraron `openai_provider`, `litellm_provider`, `litellm_rerank_provider`.
- Las factories construyen sólo FastEmbed y **fallan explícitamente** con otro
  provider (un fallback silencioso re-embedaría el corpus con otra identidad).
- Se fueron: `openai` como dependencia, el extra `litellm` y los campos
  `*_api_base` / `*_api_key` / `forward_dimensions` / `*_input_type` /
  `reranker_timeout`.

### 4. Telemetría (Logfire/OTel) — commit `baafe3d5`

Logfire es el SaaS de Pydantic; estaba apagado por defecto pero arrastraba su SDK
y todo el árbol `opentelemetry-*` beta.

- `telemetry.py` es ahora un **shim no-op** con la misma API
  (`span`, `debug_span`, `metric_counter`, `metric_histogram`, `instrument`,
  `configure`, `CodeSource`, `LogfireSpan`, `trace.get_current_span`, `Span`).
- Los call sites conservan su forma; nada registra y nada sale del proceso.
- Se borraron los campos `logfire_*`, el wiring por entrypoint, el sink remoto de
  loguru y la dependencia `logfire[fastapi]`.

## Qué queda igual (a propósito)

- `promo` de Cloud en el CLI (upsell, sin red). Se apaga con
  `BASIC_MEMORY_NO_PROMOS=1`.
- El modo cloud (`bm cloud …`) sigue existiendo: es explícito y sólo actúa con
  `cloud_api_key`/login. No se tocó.
- `bm_man` y las 17 tools MCP: sin cambios.
- Los archivos de notas siguen siendo la fuente de verdad (Markdown + SQLite).

## Estado de verificación

| Suite | Resultado |
|---|---|
| `tests/cli` | 1220 passed, 7 skipped |
| `tests/repository` + `tests/services` | 1947 passed, 95 skipped |
| `tests/api/v2` + `tests/utils` + repos tocados | 774 passed, 2 skipped |
| `ruff check src` / `ruff format --check src` | limpio |
| Suite completa | 8599 passed · 8 fallos ambientales (ver abajo) |

Fallos **de entorno**, ajenos a este branch:

- `tests/test_ci_test_selection.py` (6): el `just` instalado (1.21.0) no soporta
  `positional-arguments`.
- `tests/document_ingestion/test_pdf_inspector.py` y `test_markitdown_extractor.py`:
  requieren los extras opcionales `pdf` y `documents`.

Tests borrados por dejar de tener sentido sin SDK de telemetría: los módulos
`*telemetry*` / `*_spans`, y 6 funciones que sólo afirmaban spans exportados
(`test_memory_json_validation`, `test_pgvector_index`, `test_rerank_pipeline`,
`test_stable_rerank_pagination`).

## Cómo usarlo

```bash
cd ~/repositorios/basic-memory
git checkout local-hardening
uv sync --frozen --no-dev

export BASIC_MEMORY_NO_PROMOS=1        # apaga el promo/upsell del CLI
uv run bm doctor --json
```

Registro MCP sugerido (sin auto-update, sin analytics, aislado si es de prueba):

```json
"basic-memory": {
  "command": "uv",
  "args": ["run", "--project", "/home/sergio/repositorios/basic-memory", "bm", "mcp"],
  "env": { "BASIC_MEMORY_NO_PROMOS": "1" }
}
```

## Deuda saldada en este branch

- La identidad de vector ya no menciona `document_input_type`/`api_base`: la arma
  `embedding_provider_identity()` sobre el provider real, así que al borrar los
  providers remotos esas ramas desaparecieron solas (verificado: 0 refs en `src`).
- El alias `logfire` de los call sites se renombró a `telemetry`, y el shim quedó
  reducido a lo que el código realmente llama (`span`, `debug_span`,
  `metric_counter`, `metric_histogram`, `instrument`, `LogfireSpan`, `trace`,
  `Span`). Se fueron `configure`, `loguru_handler`, `configure_telemetry`,
  `get_logfire_handler` y `CodeSource`, que ya no tenían llamadores.
- Comentarios y docstrings sobre LiteLLM/OpenAI limpiados.

## Pendiente

- **Benchmark de embeddings multilingües** (paso 6): se dejó para el final a pedido,
  porque hay mejoras para proponer. El harness es
  `just benchmark-multilingual <modelo> <backend> <mode> <threshold>` con
  `bge-small-en`, `multilingual-minilm`, `multilingual-mpnet`,
  `multilingual-e5-large`.
