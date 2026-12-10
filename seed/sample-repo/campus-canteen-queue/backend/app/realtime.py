import json
from collections.abc import AsyncIterator

import redis
import redis.asyncio as aioredis
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.config import REDIS_URL

router = APIRouter()
_sync = redis.Redis.from_url(REDIS_URL)
CHANNEL = "tokens"


def publish_token_served(counter_id: int, number: int) -> None:
    """Publish on Redis so every API instance can push the update to its own SSE clients."""
    _sync.publish(CHANNEL, json.dumps({"counter_id": counter_id, "number": number}))


async def token_events() -> AsyncIterator[str]:
    """Forward Redis pub/sub messages to one browser as Server-Sent Events.

    If Redis restarts, this subscription is dropped and the generator ends; the browser's
    EventSource then reconnects. Messages published while it was disconnected are lost, which
    is why the board also polls /tokens/{id}/current when it reconnects.
    """
    client = aioredis.from_url(REDIS_URL)
    pubsub = client.pubsub()
    await pubsub.subscribe(CHANNEL)
    try:
        yield "retry: 3000\n\n"
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            yield f"event: token\ndata: {message['data'].decode()}\n\n"
    finally:
        await pubsub.unsubscribe(CHANNEL)
        await client.aclose()


@router.get("/board/stream")
async def board_stream():
    return StreamingResponse(token_events(), media_type="text/event-stream")
