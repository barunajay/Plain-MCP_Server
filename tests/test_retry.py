"""Tests for the exponential-backoff retry decorator."""
from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch

from apollo_mcp.utils.retry import async_retry


@pytest.mark.asyncio
async def test_succeeds_on_first_attempt():
    call_count = 0

    @async_retry(max_attempts=3)
    async def fn():
        nonlocal call_count
        call_count += 1
        return "ok"

    result = await fn()
    assert result == "ok"
    assert call_count == 1


@pytest.mark.asyncio
async def test_retries_on_failure_then_succeeds():
    call_count = 0

    @async_retry(max_attempts=3, backoff_factor=0)
    async def fn():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ConnectionError("transient")
        return "recovered"

    with patch("asyncio.sleep", new_callable=AsyncMock):
        result = await fn()

    assert result == "recovered"
    assert call_count == 3


@pytest.mark.asyncio
async def test_raises_after_all_attempts_exhausted():
    call_count = 0

    @async_retry(max_attempts=3, backoff_factor=0)
    async def fn():
        nonlocal call_count
        call_count += 1
        raise RuntimeError("always fails")

    with patch("asyncio.sleep", new_callable=AsyncMock):
        with pytest.raises(RuntimeError, match="always fails"):
            await fn()

    assert call_count == 3
