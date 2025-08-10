import logging
import shutil
import os
import socket
import sys
import uuid
import hashlib
from typing import Any, Dict, Optional
from contextvars import ContextVar
from datetime import datetime

from pythonjsonlogger import jsonlogger
from logging.handlers import TimedRotatingFileHandler

# Environment configuration
ENV = os.getenv("ENV", "dev")
SERVICE_NAME = os.getenv("SERVICE_NAME", "autodeck-api")
HOSTNAME = socket.gethostname()
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_TO_FILE = os.getenv("LOG_TO_FILE", "false").lower() == "true"
LOG_AI_CALLS = os.getenv("LOG_AI_CALLS", "false").lower() == "true"
LOG_ALLOW_EMAILS = os.getenv("LOG_ALLOW_EMAILS", "false").lower() == "true"

# Context variables for per-operation logging
ctx_request_id: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
ctx_route: ContextVar[Optional[str]] = ContextVar("route", default=None)
ctx_method: ContextVar[Optional[str]] = ContextVar("method", default=None)
ctx_ip: ContextVar[Optional[str]] = ContextVar("ip", default=None)
ctx_user_id: ContextVar[Optional[str]] = ContextVar("user_id", default=None)
ctx_presentation_id: ContextVar[Optional[str]] = ContextVar("presentation_id", default=None)
ctx_source: ContextVar[Optional[str]] = ContextVar("source", default=None)
ctx_slides_count: ContextVar[Optional[int]] = ContextVar("slides_count", default=None)
ctx_prompt_preview: ContextVar[Optional[str]] = ContextVar("prompt_preview", default=None)


def _resolve_log_dir() -> str:
    """Resolve a writable log directory.
    Prefer /var/log/autodeck; fallback to ./logs for Windows or non-writable locations.
    """
    preferred = "/var/log/autodeck"
    if os.name != "nt":
        try:
            os.makedirs(preferred, exist_ok=True)
            test = os.path.join(preferred, ".touch")
            with open(test, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(test)
            return preferred
        except Exception:
            pass
    local = os.path.join(os.getcwd(), "logs")
    os.makedirs(local, exist_ok=True)
    return local


LOG_DIR = _resolve_log_dir()
APP_LOG_FILE = os.path.join(LOG_DIR, "app.log")
AI_CALLS_LOG_FILE = os.path.join(LOG_DIR, "ai_calls.log")
ARCHIVE_DIR = os.path.join(LOG_DIR, "archive")
os.makedirs(ARCHIVE_DIR, exist_ok=True)


class _JsonFormatter(jsonlogger.JsonFormatter):
    def add_fields(self, log_record: Dict[str, Any], record: logging.LogRecord, message_dict: Dict[str, Any]) -> None:
        super().add_fields(log_record, record, message_dict)
        # Standard fields
        if "ts" not in log_record:
            log_record["ts"] = datetime.utcnow().isoformat(timespec="milliseconds") + "Z"
        log_record.setdefault("level", record.levelname)
        log_record.setdefault("service", SERVICE_NAME)
        log_record.setdefault("env", ENV)
        log_record.setdefault("hostname", HOSTNAME)
        # Context fields
        rid = ctx_request_id.get()
        if rid:
            log_record.setdefault("request_id", rid)
        route = ctx_route.get()
        if route:
            log_record.setdefault("route", route)
        method = ctx_method.get()
        if method:
            log_record.setdefault("method", method)
        ip = ctx_ip.get()
        if ip:
            log_record.setdefault("ip", ip)
        uid = ctx_user_id.get()
        if uid:
            log_record.setdefault("user_id", uid)
        pid = ctx_presentation_id.get()
        if pid:
            log_record.setdefault("presentation_id", pid)
        src = ctx_source.get()
        if src:
            log_record.setdefault("source", src)
        sc = ctx_slides_count.get()
        if sc is not None:
            log_record.setdefault("slides_count", sc)
        pp = ctx_prompt_preview.get()
        if pp:
            log_record.setdefault("prompt_preview", pp)


def _build_handler(stream: bool = True, file_path: Optional[str] = None) -> logging.Handler:
    handler: logging.Handler
    if stream:
        handler = logging.StreamHandler(stream=sys.stdout)
    else:
        # Rotate every 3 days; move rotated files to archive directory
        handler = TimedRotatingFileHandler(
            file_path,
            when="D",
            interval=3,
            backupCount=0,  # no automatic deletion; rely on external cleanup if needed
            encoding="utf-8",
            utc=True,
        )

        def _namer(default_name: str) -> str:
            # default_name is like "/path/app.log.YYYY-MM-DD"
            base = os.path.basename(default_name)
            return os.path.join(ARCHIVE_DIR, base)

        def _rotator(source: str, dest: str) -> None:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.move(source, dest)

        handler.namer = _namer  # type: ignore[attr-defined]
        handler.rotator = _rotator  # type: ignore[attr-defined]
    fmt = _JsonFormatter()
    handler.setFormatter(fmt)
    return handler


_configured_loggers: Dict[str, logging.Logger] = {}


def get_logger(name: str) -> logging.Logger:
    """Return a configured JSON logger with stdout and optional file handler."""
    if name in _configured_loggers:
        return _configured_loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))
    logger.propagate = False
    logger.handlers = []

    # stdout
    logger.addHandler(_build_handler(stream=True))

    # optional file
    if LOG_TO_FILE:
        try:
            logger.addHandler(_build_handler(stream=False, file_path=APP_LOG_FILE))
        except Exception:
            # Keep going with stdout only
            pass

    _configured_loggers[name] = logger
    return logger


def redact_prompt(value: Optional[str]) -> str:
    """Return a privacy-safe preview (first 100 chars + hash suffix)."""
    if not value:
        return ""
    preview = value[:100].replace("\n", " ").replace("\r", " ")
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:8]
    return f"{preview}…#{digest}"


def mask_email(email: Optional[str]) -> Optional[str]:
    if not email:
        return None
    if LOG_ALLOW_EMAILS:
        return email
    try:
        local, domain = email.split("@", 1)
        if not local:
            return f"*@{domain}"
        first = local[0]
        masked = first + ("*" * max(len(local) - 1, 1))
        return f"{masked}@{domain}"
    except Exception:
        return "***"


def set_request_context(
    request_id: Optional[str] = None,
    route: Optional[str] = None,
    method: Optional[str] = None,
    ip: Optional[str] = None,
    user_id: Optional[str] = None,
    presentation_id: Optional[str] = None,
    source: Optional[str] = None,
    slides_count: Optional[int] = None,
    prompt_preview: Optional[str] = None,
) -> None:
    if request_id is not None:
        ctx_request_id.set(request_id)
    if route is not None:
        ctx_route.set(route)
    if method is not None:
        ctx_method.set(method)
    if ip is not None:
        ctx_ip.set(ip)
    if user_id is not None:
        ctx_user_id.set(user_id)
    if presentation_id is not None:
        ctx_presentation_id.set(presentation_id)
    if source is not None:
        ctx_source.set(source)
    if slides_count is not None:
        ctx_slides_count.set(slides_count)
    if prompt_preview is not None:
        ctx_prompt_preview.set(prompt_preview)


def clear_request_context() -> None:
    ctx_request_id.set(None)
    ctx_route.set(None)
    ctx_method.set(None)
    ctx_ip.set(None)
    ctx_user_id.set(None)
    ctx_presentation_id.set(None)
    ctx_source.set(None)
    ctx_slides_count.set(None)
    ctx_prompt_preview.set(None)


_ai_logger: Optional[logging.Logger] = None


def _get_ai_logger() -> logging.Logger:
    global _ai_logger
    if _ai_logger:
        return _ai_logger
    logger = get_logger("ai_calls")
    # ensure dedicated file handler for ai calls
    if LOG_TO_FILE:
        try:
            needs_file = True
            for h in logger.handlers:
                if isinstance(h, logging.FileHandler) and getattr(h, "baseFilename", "") == AI_CALLS_LOG_FILE:
                    needs_file = False
                    break
            if needs_file:
                logger.addHandler(_build_handler(stream=False, file_path=AI_CALLS_LOG_FILE))
        except Exception:
            pass
    _ai_logger = logger
    return logger


def log_ai_call(**kwargs: Any) -> None:
    """Write AI call audit line when LOG_AI_CALLS=true. Never include raw prompts."""
    if not LOG_AI_CALLS:
        return
    payload = dict(kwargs or {})
    payload.pop("prompt", None)
    payload.setdefault("service", SERVICE_NAME)
    payload.setdefault("env", ENV)
    payload.setdefault("prompt_preview", ctx_prompt_preview.get() or None)
    _get_ai_logger().info("ai_call", extra=payload)


def log_request_summary(
    status: int,
    latency_ms: float,
    method: str = "POST",
    route: str = "/generate",
    ip: Optional[str] = None,
    user_id: Optional[str] = None,
    presentation_id: Optional[str] = None,
    source: Optional[str] = None,
    slides_count: Optional[int] = None,
) -> None:
    logger = get_logger("autodeck")
    extra = {
        "service": SERVICE_NAME,
        "env": ENV,
        "hostname": HOSTNAME,
        "status": status,
        "latency_ms": round(latency_ms, 2),
        "method": method,
        "route": route,
        "ip": ip,
        "user_id": user_id,
        "presentation_id": presentation_id,
        "source": source,
        "slides_count": slides_count,
    }
    logger.info("request_summary", extra=extra)


def new_request_id() -> str:
    return str(uuid.uuid4())

