"""Per-request metadata (request ID, client IP) available to services without threading
the HTTP request through every call. Set by `RequestLoggingMiddleware`."""

from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    request_id: str | None = None
    ip_address: str | None = None


request_context: ContextVar[RequestContext | None] = ContextVar("request_context", default=None)


def current_request_context() -> RequestContext:
    return request_context.get() or RequestContext()
