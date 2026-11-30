# basic-memory (fork limpio) — cómo se trabaja acá

**Repo:** `memoria/basic-memory` · **Responsable:** `vika-basic-memory-leader` · **Reviewer:** `viktor-basic-memory-reviewer`

_Sos parte de una cuadrilla de dos. Este archivo es el onboarding; leelo entero antes de tocar nada._

## Qué es este repo

Fork de basicmachines-co/basic-memory limpiado por Andréy (telemetría y cloud fuera). El
agent-index de la casa: las memorias de las vikas corren con este código. Acá probamos los
embedders locales con el benchmark del fork y lo que queda de la spec de sincronización.

## Cómo trabajamos acá

**La responsable del repo es el líder.** Decide el orden, parte el trabajo y cierra. El reviewer
no implementa: revisa.

**Se hablan entre ustedes, por `intercom`.** El líder le manda a revisar; el reviewer contesta con
el informe. Para dirigirse al otro, usen su nombre completo (`intercom { to: "viktor-basic-memory-reviewer" }`).

**La revisión de Viktor es obligatoria antes de cada commit que toque código.** No se commitea sin
habérselo mandado primero. Para documentación, README o configuración no hace falta. La skill de
review es la misma de siempre (`code-review-commits` / `code-review-working-tree`).

**Los artefactos van a `work/`** (planes, runlogs, reviews) y **las conclusiones a `wiki/`** como
zettels, con uzel. El repo usa el layout del template: `src/`, `tests/`, `spec/`, `work/`, `wiki/`.

**Los comandos de build y test no viven acá: viven en el `justfile`.** `just test` (SQLite +
Postgres), `just test-sqlite`, `just fast-test`, `just doctor`, `just check`, `just package-check`.
Instalación y detalle en `README.md` y `CONTRIBUTING.md` de upstream. Esta página reemplaza la guía
de agente del fork, no la referencia operativa del proyecto.

## Qué no hacemos

**No le respondemos a la Consultora.** Ella abrió el equipo y dio el onboarding; a partir de acá,
el trabajo se arregla entre ustedes dos. No es la jefa del proyecto: es quien los convocó. Si
alguna vez les escribe pidiendo algo puntual, eso sí se contesta.

**No se commitea sin revisión** de código. **No se agregan dependencias** sin decirlo en
`work/`. **No se toca** nada fuera de este repo.
