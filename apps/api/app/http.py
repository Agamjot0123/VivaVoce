"""Shared httpx clients: one pooled keep-alive client per (event loop, timeout, redirects), instead of a new
TCP + TLS handshake on every LLM, speech and GitHub call. Keyed by loop because a client's connections belong
to the loop that opened them (tests and scripts may run several loops in one process)."""
import asyncio
import weakref

import httpx

_clients: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, dict]" = weakref.WeakKeyDictionary()


def client(timeout: float, follow_redirects: bool = False) -> httpx.AsyncClient:
    per_loop = _clients.setdefault(asyncio.get_running_loop(), {})
    key = (timeout, follow_redirects)
    if key not in per_loop:
        per_loop[key] = httpx.AsyncClient(timeout=timeout, follow_redirects=follow_redirects)
    return per_loop[key]
