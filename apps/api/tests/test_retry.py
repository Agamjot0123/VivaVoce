"""Providers get one retry on a transient error (503/429) before the gateway falls back."""
import httpx
import pytest

from app.ai import gateway


def _err(status: int, headers: dict | None = None) -> httpx.HTTPStatusError:
    req = httpx.Request("POST", "https://x")
    return httpx.HTTPStatusError("e", request=req, response=httpx.Response(status, headers=headers, request=req))


async def test_transient_error_is_retried_once():
    calls = []

    async def call():
        calls.append(1)
        if len(calls) == 1:
            raise _err(503, {"retry-after": "0"})
        return "ok"

    assert await gateway._with_retry(call, wait=0) == "ok" and len(calls) == 2


async def test_permanent_error_is_not_retried():
    calls = []

    async def call():
        calls.append(1)
        raise _err(413)

    with pytest.raises(httpx.HTTPStatusError):
        await gateway._with_retry(call, wait=0)
    assert len(calls) == 1
