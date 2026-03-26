"""
Structured logging configuration.
"json" format is used in production so Azure Monitor / Log Analytics
can ingest and query log entries as structured data.
"text" format is used during local development for readability.
"""
from __future__ import annotations

import logging
import sys
from typing import Literal


def configure_logging(
    level: str = "INFO",
    format_style: Literal["json", "text"] = "json",
) -> None:
    """
    Configure the root logger for the MCP server process.

    In production (format_style="json"), each line is a JSON object with:
      timestamp, level, logger, message, and any extra fields.

    Args:
        level:        Logging level string, e.g. "INFO", "DEBUG".
        format_style: "json" for machine-readable output, "text" for human-readable.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    if format_style == "json":
        try:
            import structlog  # type: ignore

            structlog.configure(
                processors=[
                    structlog.stdlib.add_log_level,
                    structlog.stdlib.add_logger_name,
                    structlog.processors.TimeStamper(fmt="iso"),
                    structlog.processors.StackInfoRenderer(),
                    structlog.processors.format_exc_info,
                    structlog.processors.JSONRenderer(),
                ],
                wrapper_class=structlog.stdlib.BoundLogger,
                context_class=dict,
                logger_factory=structlog.stdlib.LoggerFactory(),
            )
            logging.basicConfig(
                level=numeric_level,
                stream=sys.stderr,
                format="%(message)s",
            )
        except ImportError:
            # Fall back to stdlib JSON-ish format if structlog is unavailable
            _configure_stdlib(numeric_level, json_like=True)
    else:
        _configure_stdlib(numeric_level, json_like=False)

    # Suppress noisy third-party loggers
    logging.getLogger("asyncpg").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def _configure_stdlib(level: int, json_like: bool) -> None:
    fmt = (
        '{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}'
        if json_like
        else "%(asctime)s [%(levelname)-8s] %(name)s: %(message)s"
    )
    logging.basicConfig(
        level=level,
        stream=sys.stderr,
        format=fmt,
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
