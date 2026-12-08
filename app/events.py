"""
SRE RAG Agent — Server-Sent Events (SSE) Broadcaster (v5.0)
Manages real-time event distribution to connected dashboard clients across workers
via Redis Pub/Sub with seamless in-memory asyncio.Queue fallback.
"""

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

import structlog

logger = structlog.get_logger()

try:
    import redis.asyncio as aioredis
    _HAS_REDIS_ASYNC = True
except Exception:
    aioredis = None
    _HAS_REDIS_ASYNC = False


def _default_redis_url() -> str:
    try:
        from config import settings
        return settings.redis_url
    except Exception:
        return "redis://redis:6379/0"


class EventBroadcaster:
    """Distributed Redis Pub/Sub event broadcaster with in-memory fallback for SSE."""

    def __init__(self, redis_url: Optional[str] = None, channel: str = "sre:events:stream"):
        self.redis_url = redis_url if redis_url is not None else _default_redis_url()
        self.channel = channel
        self._subscribers: Set[asyncio.Queue] = set()
        self._redis_client: Optional[Any] = None
        self._pubsub: Optional[Any] = None
        self._pubsub_task: Optional[asyncio.Task] = None

    def _create_redis_client(self) -> Any:
        if not _HAS_REDIS_ASYNC or not self.redis_url:
            return None
        return aioredis.from_url(
            self.redis_url,
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=1.5,
        )

    async def connect_redis(self) -> bool:
        """Connect to Redis Pub/Sub channel; fall back silently to memory if offline."""
        if self._pubsub_task and not self._pubsub_task.done():
            return True
        client = self._create_redis_client()
        if client is None:
            return False
        try:
            await client.ping()
            pubsub = client.pubsub()
            await pubsub.subscribe(self.channel)
            self._redis_client = client
            self._pubsub = pubsub
            self._pubsub_task = asyncio.create_task(self._listen_pubsub())
            logger.info("sse_redis_pubsub_connected", channel=self.channel)
            return True
        except Exception as exc:
            logger.debug("sse_redis_pubsub_offline_fallback", error=str(exc))
            try:
                await client.aclose()
            except Exception:
                pass
            self._redis_client = None
            self._pubsub = None
            return False

    async def disconnect_redis(self) -> None:
        """Cleanly cancel background Pub/Sub listener and close Redis resources."""
        if self._pubsub_task and not self._pubsub_task.done():
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
        self._pubsub_task = None

        if self._pubsub is not None:
            try:
                await self._pubsub.unsubscribe(self.channel)
                await self._pubsub.close()
            except Exception:
                pass
            self._pubsub = None

        if self._redis_client is not None:
            try:
                await self._redis_client.aclose()
            except Exception:
                pass
            self._redis_client = None

    async def _listen_pubsub(self) -> None:
        """Forward incoming Redis Pub/Sub messages to local SSE subscriber queues."""
        while self._pubsub is not None:
            try:
                message = await self._pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=0.5
                )
                if message and message.get("type") == "message":
                    raw = message.get("data")
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8", errors="replace")
                    payload = json.loads(raw)
                    self._dispatch_local(payload)
                else:
                    await asyncio.sleep(0.02)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug("sse_redis_pubsub_listen_stopped", error=str(exc))
                break

    def _dispatch_local(self, payload: Dict[str, Any]) -> None:
        """Non-blocking fan-out to local worker subscriber queues."""
        if not self._subscribers:
            return
        dead_queues = []
        for q in list(self._subscribers):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                dead_queues.append(q)
        for dq in dead_queues:
            self._subscribers.discard(dq)

    async def subscribe(self) -> asyncio.Queue:
        """Register a new client connection."""
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.add(q)
        logger.info("sse_client_subscribed", total_subscribers=len(self._subscribers))
        return q

    async def unsubscribe(self, q: asyncio.Queue) -> None:
        """Unregister a disconnected client."""
        self._subscribers.discard(q)
        logger.info("sse_client_unsubscribed", total_subscribers=len(self._subscribers))

    async def publish(self, event_type: str, data: Dict[str, Any]) -> None:
        """Publish an event across workers via Redis Pub/Sub, or locally if offline."""
        payload = {
            "event": event_type,
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if self._redis_client is not None:
            try:
                await self._redis_client.publish(self.channel, json.dumps(payload))
                return
            except Exception as exc:
                logger.debug("sse_redis_publish_fallback", error=str(exc))

        self._dispatch_local(payload)


# Global singleton broadcaster
broadcaster = EventBroadcaster()
