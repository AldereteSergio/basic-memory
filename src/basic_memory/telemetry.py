"""Local telemetry shim: spans, metrics and tracing that do nothing.

Basic Memory originally wired Logfire (Pydantic's SaaS) plus OpenTelemetry for
spans, counters and histograms. This build is local-only, so the SDK is gone and
these names stay as inert stand-ins: every call site keeps its shape, allocates a
throwaway object, records nothing and never touches the network.

`USES_LOGFIRE` is False so callers can assert the SDK is not in play.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any, Callable, Final, TypeVar

REPOSITORY_URL: Final = "https://github.com/basicmachines-co/basic-memory"
ROOT_PATH: Final = "src/basic_memory"
DEBUG_SPAN_LEVEL: Final = "debug"
USES_LOGFIRE: Final = False

_F = TypeVar("_F", bound=Callable[..., Any])


class LogfireSpan(AbstractContextManager["LogfireSpan"]):
    """Inert span: accepts attributes and discards them."""

    __slots__ = ("message", "attributes")

    def __init__(self, msg_template: str = "", /, **attributes: Any) -> None:
        self.message = msg_template
        self.attributes = attributes

    def __enter__(self) -> "LogfireSpan":
        return self

    def __exit__(self, *exc_info: Any) -> None:
        return None

    def set_attribute(self, key: str, value: Any) -> None:
        return None

    def set_attributes(self, attributes: dict[str, Any]) -> None:
        return None

    def add_event(self, name: str, **attributes: Any) -> None:
        return None

    def record_exception(self, exception: BaseException) -> None:
        return None

    def info(self, *args: Any, **kwargs: Any) -> None:
        return None

    def warning(self, *args: Any, **kwargs: Any) -> None:
        return None

    def error(self, *args: Any, **kwargs: Any) -> None:
        return None

    def debug(self, *args: Any, **kwargs: Any) -> None:
        return None


# Annotation alias: `logfire.LogfireSpan` and OpenTelemetry's `Span` collapse here.
Span = LogfireSpan


class Metric:
    """Inert counter/histogram: every add/record is dropped."""

    __slots__ = ("name",)

    def __init__(self, name: str = "") -> None:
        self.name = name

    def add(self, value: Any = 1, attributes: dict[str, Any] | None = None) -> None:
        return None

    def record(self, value: Any, attributes: dict[str, Any] | None = None) -> None:
        return None


class _Tracer:
    """Stand-in for `opentelemetry.trace`."""

    def get_current_span(self) -> LogfireSpan:
        return LogfireSpan()

    def get_tracer(self, name: str = "", **kwargs: Any) -> "_Tracer":
        return self

    def start_as_current_span(self, name: str = "", **kwargs: Any) -> LogfireSpan:
        return LogfireSpan(name)


trace = _Tracer()


class CodeSource:
    """Stand-in for `logfire.CodeSource`."""

    __slots__ = ("repository", "revision", "root_path")

    def __init__(self, *, repository: str = "", revision: str = "", root_path: str = "") -> None:
        self.repository = repository
        self.revision = revision
        self.root_path = root_path


def span(msg_template: str = "", /, **attributes: Any) -> LogfireSpan:
    return LogfireSpan(msg_template, **attributes)


def debug_span(msg_template: str = "", /, **attributes: Any) -> LogfireSpan:
    """Diagnostic span: recorded by Logfire only at debug level; inert here."""
    return LogfireSpan(msg_template, **attributes)


def metric_counter(name: str = "", **kwargs: Any) -> Metric:
    return Metric(name)


def metric_histogram(name: str = "", **kwargs: Any) -> Metric:
    return Metric(name)


def instrument(*args: Any, **kwargs: Any) -> Any:
    """Decorator stand-in for `logfire.instrument`, usable bare or called."""

    def decorate(fn: _F) -> _F:
        return fn

    if args and callable(args[0]) and not isinstance(args[0], str):
        return args[0]
    return decorate


def configure(**kwargs: Any) -> None:
    return None


def loguru_handler() -> None:
    """No Logfire sink, so loguru never gets a remote handler."""
    return None


def configure_telemetry(
    service_name: str,
    *,
    environment: str,
    service_version: str | None = None,
    enable_logfire: bool = False,
    send_to_logfire: bool = False,
    log_level: str = "INFO",
) -> bool:
    """Always disabled: there is no telemetry backend in this build."""
    return False


def get_logfire_handler() -> None:
    return None
