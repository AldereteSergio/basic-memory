"""Corpus de la casa: la memoria real de vika-memoria, con juicios de relevancia propios.

Por qué existe: el corpus del fork (`multilingual-retrieval-v2`) es inglés/asiático y no dice nada
sobre cómo se comporta un embedder con las notas que la casa escribe de verdad — castellano,
algo de ruso, documentación técnica en inglés. Acá las 52 notas reales del repo `vika-memoria` se
indexan tal cual (cuerpo sin frontmatter), y cada query lleva su juicio: los permalinks que
deberían aparecer.

Los juicios los escribí yo leyendo las notas, así que la muestra tiene un solo anotador. Las
queries son paráfrasis y no copian el título de la nota; los términos técnicos que aparecen son
los que un humano usaría buscando, no los que están en el archivo. Las negativas se verificaron
contra el corpus completo (`wireguard`, `borscht`, `playstation`, `moscú`: cero apariciones).

El corpus queda pineado al commit del clon con el que se midió: si `vika-memoria` avanzó, el
módulo se niega a correr (los juicios podrían estar apuntando a contenido que cambió) salvo que se
pida explícitamente `HOUSE_CORPUS_ALLOW_DRIFT=1`. Así un pull no mueve números en silencio.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from semantic.multilingual_corpus import (
    MultilingualCorpus,
    MultilingualDocument,
    MultilingualQuery,
    RetrievalCaseKind,
)

# Commit de vika-memoria con el que se midió (2026-11-30). Los juicios de abajo están escritos
# contra el contenido de ese snapshot.
PINNED_REPO_COMMIT = "9929b39"

DEFAULT_REPO_ROOT = Path("F:/Programacion/vika-memoria")

# Un query por intención real de búsqueda. `targets` son rutas del repo; el módulo las convierte
# a permalinks para que el juicio siga la nota aunque el archivo se mueva de carpeta.
QUERY_SPECS: tuple[dict[str, object], ...] = (
    {
        "name": "es-dolor-cabeza-22nov",
        "text": "dolor de cabeza por estrés y trabajo hasta la madrugada",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("personas/Andréy — dolores de cabeza (bitácora).md",),
    },
    {
        "name": "es-ronquido-lengua",
        "text": "por qué ronca y qué tiene que ver la lengua y el gimnasio",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("personas/Andréy — salud y autocuidado.md",),
    },
    {
        "name": "es-presupuesto-investigacion",
        "text": "cuánto saldo de investigación aguanta y qué conviene usar primero",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("indices/Reglas de gasto (zond y búsquedas).md",),
    },
    {
        "name": "es-horario-charla",
        "text": "a qué hora no se puede charlar porque está en el laburo",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("indices/Casa — acuerdos diarios.md",),
    },
    {
        "name": "es-internet-lenta",
        "text": "por qué la conexión de casa va a 13 Mbps si el plan es de 300",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("infraestructura/Red de casa- Sagemcom FAST3890V3 (Telecentro).md",),
    },
    {
        "name": "es-credencial-forgejo-celu",
        "text": "dónde está guardada la credencial para entrar a Forgejo desde el celular",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("indices/Vika-Termux — acceso a Forgejo.md",),
    },
    {
        "name": "es-gatas-nombres",
        "text": "cómo se llaman las dos gatas y cuál es la gordita naranja",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("personas/Mama Arcelia y las gatas.md",),
    },
    {
        "name": "es-recital-precio",
        "text": "cuánto salió la entrada del recital de Paramore",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("personas/Flor (Coris).md",),
    },
    {
        "name": "es-selfie-modelo-imagen",
        "text": "con qué modelo de imagen se genera la cara oficial y cuánto cuesta cada foto",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("estudio/Recursos- familia de modelos de imagen (Recraft).md",),
    },
    {
        "name": "es-errores-no-repetir",
        "text": "qué errores ya cometimos y no hay que volver a cometer",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("indices/Lecciones aprendidas.md",),
    },
    {
        "name": "es-retratos-pi-selector",
        "text": "cómo se configura el selector de retratos animados de pi",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("proyectos/pi-emote-lab/Readme.md",),
    },
    {
        "name": "es-personas-openwebui",
        "text": "cómo se exponen las personas de Open WebUI como modelos compatibles",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("proyectos/personas-proxy/Readme.md",),
    },
    {
        "name": "es-jornada-28nov",
        "text": "qué pasó el 28 de noviembre en casa",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("jornadas/Jornada del 28-nov-2026.md",),
    },
    {
        "name": "es-novafuria-socios",
        "text": "quién es Mauro y qué empresa de IA armó con Andréy",
        "language": "es",
        "kind": RetrievalCaseKind.SAME_LANGUAGE,
        "targets": ("personas/Mauro Alderete.md", "proyectos/Proyecto- Novafuria.md"),
    },
    {
        "name": "en-tooth-tongue-snoring",
        "text": "does he snore because of how his tongue rests at night",
        "language": "en",
        "kind": RetrievalCaseKind.CROSS_LANGUAGE,
        "targets": ("personas/Andréy — salud y autocuidado.md",),
    },
    {
        "name": "en-selfie-cost",
        "text": "how much does each generated portrait cost",
        "language": "en",
        "kind": RetrievalCaseKind.CROSS_LANGUAGE,
        "targets": ("estudio/Recursos- familia de modelos de imagen (Recraft).md",),
    },
    {
        "name": "en-power-supply-incident",
        "text": "what happened with the computer power supply and the GPU cables",
        "language": "en",
        "kind": RetrievalCaseKind.CROSS_LANGUAGE,
        "targets": ("infraestructura/Infra- PC sergio-pc.md",),
    },
    {
        "name": "ru-parol-router",
        "text": "где хранится пароль от роутера",
        "language": "ru",
        "kind": RetrievalCaseKind.CROSS_LANGUAGE,
        "targets": ("infraestructura/Red de casa- Sagemcom FAST3890V3 (Telecentro).md",),
    },
    {
        "name": "ru-imena-koshek",
        "text": "как зовут кошек и какая из них толстая",
        "language": "ru",
        "kind": RetrievalCaseKind.CROSS_LANGUAGE,
        "targets": ("personas/Mama Arcelia y las gatas.md",),
    },
    {
        "name": "ru-token-forgejo",
        "text": "куда положить токен чтобы зайти на форджео с телефона",
        "language": "ru",
        "kind": RetrievalCaseKind.CROSS_LANGUAGE,
        "targets": ("indices/Vika-Termux — acceso a Forgejo.md",),
    },
    {
        "name": "mixed-provider-personas",
        "text": "settings del provider personas en models.json",
        "language": "es",
        "kind": RetrievalCaseKind.MIXED_LANGUAGE,
        "targets": ("proyectos/personas-proxy/Readme.md",),
    },
    {
        "name": "mixed-mirror-force",
        "text": "el force del mirror desde GitHub hacia el espejo, nunca al revés",
        "language": "es",
        "kind": RetrievalCaseKind.MIXED_LANGUAGE,
        "targets": ("proyectos/deepinfra-lab/wiki/DEC-001.md",),
    },
    {
        "name": "chunk-proyecto-sin-carpeta",
        "text": "qué pasa si el proyecto todavía no tiene carpeta en la memoria",
        "language": "es",
        "kind": RetrievalCaseKind.CHUNK_BOUNDARY,
        "targets": ("docs/metodologia-de-memoria.md",),
        "required_chunk_text": "el proyecto no tiene carpeta de memoria",
    },
    {
        "name": "chunk-conexion-celu-ssh",
        "text": "cómo llegó el ssh del celular a la PC y con qué IP de Tailscale",
        "language": "es",
        "kind": RetrievalCaseKind.CHUNK_BOUNDARY,
        "targets": ("indices/Casa — acuerdos diarios.md",),
        "required_chunk_text": "100.83.255.36",
    },
    {
        "name": "neg-borscht",
        "text": "cómo se prepara el borscht de la abuela",
        "language": "es",
        "kind": RetrievalCaseKind.NEGATIVE,
        "targets": (),
    },
    {
        "name": "neg-playstation",
        "text": "cuánto sale la PlayStation 5 en Argentina",
        "language": "es",
        "kind": RetrievalCaseKind.NEGATIVE,
        "targets": (),
    },
    {
        "name": "neg-distancia-moscu",
        "text": "cuántos kilómetros hay de Buenos Aires a Moscú",
        "language": "es",
        "kind": RetrievalCaseKind.NEGATIVE,
        "targets": (),
    },
    {
        "name": "neg-wireguard",
        "text": "cómo se configura WireGuard en el router de casa",
        "language": "es",
        "kind": RetrievalCaseKind.NEGATIVE,
        "targets": (),
    },
)


def repo_root() -> Path:
    configured = os.getenv("HOUSE_CORPUS_ROOT")
    return Path(configured).expanduser() if configured else DEFAULT_REPO_ROOT


def permalink_for(relative_path: Path) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", relative_path.with_suffix("").as_posix().lower()).strip("-")
    return f"house/{slug}"


def _note_body(text: str) -> str:
    """Drop the YAML frontmatter: the retrieval question is about the note, not its metadata."""
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4 :].lstrip("\n")
    return text


def _note_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def _language_of(text: str) -> str:
    return "ru" if re.search(r"[\u0400-\u04FF]", text) else "es"


def load_documents(root: Path | None = None) -> tuple[MultilingualDocument, ...]:
    base = root or repo_root()
    if not base.is_dir():
        raise FileNotFoundError(f"vika-memoria clone not found at {base}; set HOUSE_CORPUS_ROOT")
    documents: list[MultilingualDocument] = []
    for path in sorted(p for p in base.rglob("*.md") if ".git" not in p.parts):
        relative = path.relative_to(base)
        text = path.read_text(encoding="utf-8", errors="replace")
        body = _note_body(text)
        documents.append(
            MultilingualDocument(
                title=_note_title(text, relative.stem),
                permalink=permalink_for(relative),
                language=_language_of(body),
                content=body,
            )
        )
    return tuple(documents)


def build_queries(documents: tuple[MultilingualDocument, ...]) -> tuple[MultilingualQuery, ...]:
    by_path = {relative: permalink_for(Path(relative)) for relative in _relative_paths()}
    queries: list[MultilingualQuery] = []
    for spec in QUERY_SPECS:
        targets = tuple(spec["targets"])  # type: ignore[arg-type]
        permalinks = []
        for target in targets:
            if target not in by_path:
                raise KeyError(f"Query {spec['name']!r} targets a missing note: {target!r}")
            permalinks.append(by_path[target])
        queries.append(
            MultilingualQuery(
                name=str(spec["name"]),
                text=str(spec["text"]),
                language=str(spec["language"]),
                kind=spec["kind"],  # type: ignore[arg-type]
                relevant_permalinks=tuple(permalinks),
                required_chunk_text=spec.get("required_chunk_text"),  # type: ignore[arg-type]
            )
        )
    return tuple(queries)


def _relative_paths() -> tuple[str, ...]:
    base = repo_root()
    return tuple(
        path.relative_to(base).as_posix()
        for path in sorted(p for p in base.rglob("*.md") if ".git" not in p.parts)
    )


def repo_commit(base: Path) -> str:
    """Return the short HEAD of the corpus clone, failing loudly if it is not a git repo."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(base), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"Cannot resolve the HEAD commit of {base}: {exc}") from exc
    return completed.stdout.strip()


def build_corpus(root: Path | None = None) -> MultilingualCorpus:
    base = root or repo_root()
    commit = repo_commit(base)
    if commit != PINNED_REPO_COMMIT and os.getenv("HOUSE_CORPUS_ALLOW_DRIFT") != "1":
        raise RuntimeError(
            f"vika-memoria is at {commit}, corpus judgments were written against "
            f"{PINNED_REPO_COMMIT}. Re-verify the queries against the new notes, then bump "
            "PINNED_REPO_COMMIT (or set HOUSE_CORPUS_ALLOW_DRIFT=1 for an exploratory run)."
        )
    documents = load_documents(base)
    return MultilingualCorpus(
        version=f"vika-memoria-{PINNED_REPO_COMMIT}",
        documents=documents,
        queries=build_queries(documents),
    )
