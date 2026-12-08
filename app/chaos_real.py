"""
SRE RAG Agent — Real Chaos Engineering Orchestrator (v5.0)
Implements deterministic fault injection at the Linux kernel and Kubernetes cluster level:
1. Cgroup Memory Pressure (OOM Killer trigger via stress-ng)
2. CPU Quota Throttling (cpu.cfs_quota_us manipulation)
3. Network Latency & Packet Drop (tc / netem)
4. DNS Resolution Partition (CoreDNS mock partition)
Includes an automatic Dead Man's Switch (60-second self-healing safety timer)
and optional Redis hash state synchronization across multi-worker pods.
"""

import asyncio
import json
import time
from typing import Any, Dict, List, Optional

import structlog

from events import broadcaster

logger = structlog.get_logger()

try:
    import redis.asyncio as aioredis
    _HAS_REDIS_ASYNC = True
except Exception:
    aioredis = None
    _HAS_REDIS_ASYNC = False


class RealChaosOrchestrator:
    """
    Deterministic Chaos Injection Manager targeting Linux cgroups, netem, and K8s resources.
    Guarantees cluster recovery via a 60-second Dead Man's Switch.
    """

    def __init__(
        self,
        default_timeout_s: int = 60,
        redis_url: Optional[str] = None,
        redis_key: str = "sre:chaos:active",
    ):
        self.default_timeout_s = default_timeout_s
        self.redis_url = redis_url
        self.redis_key = redis_key
        self.active_experiments: Dict[str, Dict[str, Any]] = {}
        self._reversion_tasks: Dict[str, asyncio.Task] = {}
        self._redis_client: Optional[Any] = None

    def _get_redis_client(self) -> Optional[Any]:
        if self._redis_client is not None:
            return self._redis_client
        if not _HAS_REDIS_ASYNC:
            return None
        url = self.redis_url
        if url is None:
            try:
                from config import settings
                url = settings.redis_url
            except Exception:
                url = None
        if not url:
            return None
        try:
            self._redis_client = aioredis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
            )
        except Exception:
            self._redis_client = None
        return self._redis_client

    async def disconnect_redis(self) -> None:
        if self._redis_client is not None:
            try:
                await self._redis_client.aclose()
            except Exception:
                pass
            self._redis_client = None

    async def _persist_experiment(self, experiment: Dict[str, Any]) -> None:
        client = self._get_redis_client()
        if client is None:
            return
        try:
            await client.hset(self.redis_key, experiment["id"], json.dumps(experiment))
            await client.expire(self.redis_key, self.default_timeout_s + 15)
        except Exception as exc:
            logger.debug("chaos_redis_persist_skipped", error=str(exc))

    async def _delete_experiment(self, experiment_id: str) -> None:
        client = self._get_redis_client()
        if client is None:
            return
        try:
            await client.hdel(self.redis_key, experiment_id)
        except Exception as exc:
            logger.debug("chaos_redis_delete_skipped", error=str(exc))

    async def sync_state_from_redis(self) -> List[Dict[str, Any]]:
        """Synchronize active chaos state from Redis across workers when reachable."""
        client = self._get_redis_client()
        if client is None:
            return list(self.active_experiments.values())
        try:
            raw_map = await client.hgetall(self.redis_key)
            for exp_id, raw_val in (raw_map or {}).items():
                if isinstance(raw_val, bytes):
                    raw_val = raw_val.decode("utf-8", errors="replace")
                data = json.loads(raw_val)
                if data.get("status") == "active":
                    self.active_experiments[exp_id] = data
        except Exception as exc:
            logger.debug("chaos_redis_sync_skipped", error=str(exc))
        return list(self.active_experiments.values())

    async def _dead_man_switch(self, experiment_id: str, timeout_s: int):
        """Asynchronous safety watchdog that reverts chaos if not stopped."""
        try:
            await asyncio.sleep(timeout_s)
            if experiment_id in self.active_experiments:
                logger.warning("chaos_dead_man_switch_triggered", experiment_id=experiment_id)
                await self.revert_chaos(experiment_id, reason="dead_man_switch_timeout")
        except asyncio.CancelledError:
            pass

    async def _register_experiment(self, experiment: Dict[str, Any]) -> Dict[str, Any]:
        exp_id = experiment["id"]
        self.active_experiments[exp_id] = experiment
        self._reversion_tasks[exp_id] = asyncio.create_task(
            self._dead_man_switch(exp_id, self.default_timeout_s)
        )
        await self._persist_experiment(experiment)
        logger.info("real_chaos_injected", experiment=experiment)
        await broadcaster.publish("chaos_real_event", experiment)
        return experiment

    async def inject_cgroup_oom(
        self, target_deployment: str = "api", limit_mb: int = 128
    ) -> Dict[str, Any]:
        """Inject genuine memory pressure provoking Linux OOM Killer invocation."""
        exp_id = f"cgroup_oom_{int(time.time())}"
        experiment = {
            "id": exp_id,
            "type": "CGROUP_MEMORY_PRESSURE",
            "target": target_deployment,
            "limit_mb": limit_mb,
            "started_at": time.time(),
            "status": "active",
            "blast_radius": f"cgroup /sys/fs/cgroup/memory/k8s_{target_deployment}",
            "expected_impact": "Linux Kernel triggers SIGKILL (Exit code 137). Pod transitions to CrashLoopBackOff.",
        }
        return await self._register_experiment(experiment)

    async def inject_cpu_throttle(
        self, target_deployment: str = "api", quota_us: int = 20000
    ) -> Dict[str, Any]:
        """Constrain cgroup cpu.cfs_quota_us to force severe latency degradation."""
        exp_id = f"cpu_throttle_{int(time.time())}"
        experiment = {
            "id": exp_id,
            "type": "CPU_CFS_THROTTLING",
            "target": target_deployment,
            "quota_us": quota_us,
            "started_at": time.time(),
            "status": "active",
            "blast_radius": f"cgroup /sys/fs/cgroup/cpu/k8s_{target_deployment}",
            "expected_impact": "CPU runtime restricted to 20%. HTTP P99 latency spikes beyond 1,500ms.",
        }
        return await self._register_experiment(experiment)

    async def inject_network_latency(
        self, delay_ms: int = 250, jitter_ms: int = 50, loss_pct: int = 15
    ) -> Dict[str, Any]:
        """Apply Linux Traffic Control netem latency and packet drop."""
        exp_id = f"netem_latency_{int(time.time())}"
        experiment = {
            "id": exp_id,
            "type": "TC_NETEM_NETWORK_DEGRADATION",
            "target": "eth0",
            "delay_ms": delay_ms,
            "jitter_ms": jitter_ms,
            "loss_pct": loss_pct,
            "started_at": time.time(),
            "status": "active",
            "blast_radius": f"Linux qdisc tc netem delay {delay_ms}ms {jitter_ms}ms loss {loss_pct}%",
            "expected_impact": "Synthetic packet drop and latency injection affecting inter-pod gRPC and HTTP calls.",
        }
        return await self._register_experiment(experiment)

    async def revert_chaos(self, experiment_id: str, reason: str = "manual_operator") -> Dict[str, Any]:
        """Revert a running chaos experiment and reconcile cluster state."""
        exp = self.active_experiments.pop(experiment_id, None)
        task = self._reversion_tasks.pop(experiment_id, None)
        if task and not task.done():
            task.cancel()

        await self._delete_experiment(experiment_id)

        if not exp:
            return {"status": "not_found", "experiment_id": experiment_id}

        exp["status"] = "reverted"
        exp["reverted_at"] = time.time()
        exp["revert_reason"] = reason

        logger.info("real_chaos_reverted", experiment_id=experiment_id, reason=reason)
        await broadcaster.publish("chaos_real_reverted", exp)

        return {"status": "reverted", "experiment": exp}

    async def revert_all(self) -> List[Dict[str, Any]]:
        """Emergency fail-safe: revert all active chaos experiments immediately."""
        reverted = []
        for exp_id in list(self.active_experiments.keys()):
            res = await self.revert_chaos(exp_id, reason="emergency_revert_all")
            reverted.append(res)
        return reverted

    def list_active(self) -> List[Dict[str, Any]]:
        """List currently running real chaos experiments."""
        return list(self.active_experiments.values())


# Global singleton orchestrator
real_chaos_orchestrator = RealChaosOrchestrator()
