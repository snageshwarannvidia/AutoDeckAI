import time
import traceback
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.logging_config import (
    get_logger,
    new_request_id,
    set_request_context,
    clear_request_context,
    log_request_summary,
)

logger = get_logger("autodeck")


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        rid = new_request_id()
        route = request.url.path
        method = request.method
        ip = request.client.host if request.client else None

        set_request_context(request_id=rid, route=route, method=method, ip=ip, source="fastapi")

        start = time.perf_counter()
        try:
            response = await call_next(request)
            latency_ms = (time.perf_counter() - start) * 1000
            log_request_summary(
                status=response.status_code,
                latency_ms=latency_ms,
                method=method,
                route=route,
                ip=ip,
                source="fastapi",
            )
            return response
        except Exception as e:
            latency_ms = (time.perf_counter() - start) * 1000
            logger.error(
                "request_error",
                extra={
                    "exception_type": type(e).__name__,
                    "message": str(e),
                    "stacktrace": traceback.format_exc(),
                },
            )
            log_request_summary(
                status=500,
                latency_ms=latency_ms,
                method=method,
                route=route,
                ip=ip,
                source="fastapi",
            )
            raise
        finally:
            clear_request_context()

