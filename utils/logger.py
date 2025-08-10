import logging
from typing import Optional

from app.logging_config import get_logger as _get_json_logger


class AutoDeckLogger:
    """Centralized logging utility for AUTO DECK AI (JSON-formatted)."""

    _instance: Optional["AutoDeckLogger"] = None
    _logger: Optional[logging.Logger] = None

    def __new__(cls) -> "AutoDeckLogger":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._logger is None:
            self._logger = _get_json_logger("autodeck")

    def get_logger(self) -> logging.Logger:
        return self._logger

    def info(self, message: str, **kwargs):
        self._logger.info(message, extra=kwargs or {})

    def error(self, message: str, **kwargs):
        self._logger.error(message, extra=kwargs or {})

    def warning(self, message: str, **kwargs):
        self._logger.warning(message, extra=kwargs or {})

    def debug(self, message: str, **kwargs):
        self._logger.debug(message, extra=kwargs or {})

    def exception(self, message: str, **kwargs):
        # Include traceback
        self._logger.exception(message, extra=kwargs or {})


# Global logger instance
logger = AutoDeckLogger()