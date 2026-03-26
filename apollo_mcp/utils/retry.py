"""
Exponential-backoff retry decorator for async functions.
Applied to all outbound network calls (API Gateway, Apollo App).
"""
from __future__ import annotations

import asyncio
import functools
import logging
from typing import Callable, TypeVar

log = logging.getLogger(__name__)

F = TypeVar("F")


def async_retry(
    max_attempts: int = 3,
    backoff_factor: float = 0.5,
    retriable_exceptions: tuple = (Exception,),
) -> Callable:
    """
    Decorator that retries an async function with exponential backoff.

    Args:
        max_attempts:         Total number of attempts (including the first).
        backoff_factor:       Multiplier for wait time: wait = backoff_factor * 2^(attempt-1)
        retriable_exceptions: Only retry on these exception types (default: all).

    Example:
        @async_retry(max_attempts=3, backoff_factor=0.5)
        async def call_external_api(...):
            ...
    """
    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            last_exc: Exception | None = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await fn(*args, **kwargs)
                except retriable_exceptions as exc:
                    last_exc = exc
                    if attempt == max_attempts:
                        log.error(
                            "All %d attempts failed for %s: %s",
                            max_attempts,
                            fn.__qualname__,
                            exc,
                        )
                        raise
                    wait_secs = backoff_factor * (2 ** (attempt - 1))
                    log.warning(
                        "Attempt %d/%d failed for %s (retrying in %.1fs): %s",
                        attempt,
                        max_attempts,
                        fn.__qualname__,
                        wait_secs,
                        exc,
                    )
                    await asyncio.sleep(wait_secs)
            raise last_exc  # unreachable, but makes type-checkers happy

        return wrapper

    return decorator
