import asyncio
import json

import pytest

from chaos_real import RealChaosOrchestrator
from events import EventBroadcaster


@pytest.mark.asyncio
async def test_broadcaster_publishes_via_memory_fallback_when_redis_unavailable():
    b = EventBroadcaster(redis_url="redis://nonexistent-host:6399/0")
    await b.connect_redis()  # Must not raise
    q = await b.subscribe()
    await b.publish("agent_stream", {"phase": "OBSERVE", "thought": "offline test"})
    msg = await asyncio.wait_for(q.get(), timeout=1.0)
    assert msg["event"] == "agent_stream"
    assert msg["data"]["thought"] == "offline test"
    await b.unsubscribe(q)
    await b.disconnect_redis()


@pytest.mark.asyncio
async def test_broadcaster_forwards_events_via_redis_pubsub_when_connected(monkeypatch):
    published_messages: list[tuple[str, str]] = []

    class FakePubSub:
        def __init__(self):
            self.subscribed = False
            self._queue: asyncio.Queue = asyncio.Queue()

        async def subscribe(self, channel: str):
            self.subscribed = True

        async def unsubscribe(self, channel: str):
            self.subscribed = False

        async def close(self):
            return None

        async def get_message(self, ignore_subscribe_messages: bool = True, timeout: float = 0.5):
            try:
                raw = await asyncio.wait_for(self._queue.get(), timeout=0.05)
                return {"type": "message", "data": raw}
            except asyncio.TimeoutError:
                return None

    fake_pubsub = FakePubSub()

    class FakeRedisClient:
        async def ping(self):
            return True

        async def publish(self, channel: str, payload: str):
            published_messages.append((channel, payload))
            await fake_pubsub._queue.put(payload)
            return 1

        def pubsub(self):
            return fake_pubsub

        async def aclose(self):
            return None

    b = EventBroadcaster(redis_url="redis://localhost:6379/0")
    monkeypatch.setattr(b, "_create_redis_client", lambda: FakeRedisClient())

    await b.connect_redis()
    q = await b.subscribe()
    await b.publish("approval_update", {"approval_id": "apr-500", "status": "pending_approval"})

    msg = await asyncio.wait_for(q.get(), timeout=2.0)
    assert msg["event"] == "approval_update"
    assert msg["data"]["approval_id"] == "apr-500"
    assert any(ch == b.channel for ch, _ in published_messages)

    await b.unsubscribe(q)
    await b.disconnect_redis()


@pytest.mark.asyncio
async def test_chaos_orchestrator_preserves_dead_mans_switch_with_memory_fallback():
    orch = RealChaosOrchestrator(default_timeout_s=1)
    exp = await orch.inject_cpu_throttle("api", quota_us=10000)
    assert len(orch.list_active()) == 1
    await asyncio.sleep(1.2)
    assert len(orch.list_active()) == 0
    assert exp["id"] not in orch.active_experiments


@pytest.mark.asyncio
async def test_chaos_orchestrator_syncs_active_state_with_redis(monkeypatch):
    hash_store: dict[str, str] = {}

    class FakeRedis:
        async def hset(self, key: str, field: str, value: str):
            hash_store[field] = value

        async def hdel(self, key: str, field: str):
            hash_store.pop(field, None)

        async def hgetall(self, key: str):
            return dict(hash_store)

        async def expire(self, key: str, ttl: int):
            return True

    orch = RealChaosOrchestrator(default_timeout_s=5, redis_url="redis://localhost:6379/0")
    orch._redis_client = FakeRedis()

    exp = await orch.inject_cgroup_oom("api", limit_mb=128)
    assert exp["id"] in hash_store
    parsed = json.loads(hash_store[exp["id"]])
    assert parsed["type"] == "CGROUP_MEMORY_PRESSURE"

    synced = await orch.sync_state_from_redis()
    assert len(synced) == 1
    assert synced[0]["id"] == exp["id"]

    await orch.revert_chaos(exp["id"], reason="test_cleanup")
    assert exp["id"] not in hash_store
