import logging
import sys
from typing import Any

import structlog
from structlog.stdlib import BoundLogger, LoggerFactory, ProcessorFormatter

_configured = False
_SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}


def redact_sensitive_fields(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    for key in event_dict:
        if key.casefold() in _SENSITIVE_FIELDS:
            event_dict[key] = "***"
    return event_dict


def _processors() -> list[Any]:
    return [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", key="timestamp", utc=True),
        redact_sensitive_fields,
    ]


def configure_logging(level: int = logging.INFO) -> None:
    global _configured
    app_logger = logging.getLogger("app")
    if not _configured:
        event_processors = _processors()
        structlog.configure(
            processors=[
                *event_processors,
                ProcessorFormatter.wrap_for_formatter,
            ],
            logger_factory=LoggerFactory(),
            wrapper_class=BoundLogger,
            cache_logger_on_first_use=True,
        )

        formatter = ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=event_processors,
        )
        if not any(
            getattr(handler, "_netpulse_json_handler", False)
            for handler in app_logger.handlers
        ):
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(formatter)
            setattr(handler, "_netpulse_json_handler", True)
            app_logger.addHandler(handler)
        app_logger.propagate = False
        app_logger.setLevel(level)
    _configured = True
