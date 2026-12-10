import asyncio

from app import http


async def _get_twice():
    return http.client(10), http.client(10), http.client(20)


def test_clients_are_shared_within_a_loop_and_separate_across_loops():
    a, b, c = asyncio.run(_get_twice())
    assert a is b and a is not c
    d, _, _ = asyncio.run(_get_twice())
    assert d is not a
