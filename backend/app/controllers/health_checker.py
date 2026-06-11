import asyncio
import json
import logging
from datetime import datetime, timezone

import aiohttp

from app.config import settings
from app.database import get_db
from app.docker_runtime.manager import DockerManager
from app.utils.events import emit_event

logger = logging.getLogger(__name__)
docker_mgr = DockerManager()


async def probe_http(ip: str, port: int, path: str) -> bool:
    url = f"http://{ip}:{port}{path}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=3)) as resp:
                return 200 <= resp.status < 300
    except Exception:
        return False


async def probe_tcp(ip: str, port: int) -> bool:
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, port), timeout=3
        )
        writer.close()
        await writer.wait_closed()
        return True
    except Exception:
        return False


async def check_pod(pod: dict):
    hc_raw = pod["health_check"]
    if not hc_raw:
        return
    hc = json.loads(hc_raw) if isinstance(hc_raw, str) else hc_raw
    if not hc:
        return

    container_id = pod["container_id"]
    if not container_id:
        return

    ip = await docker_mgr.get_container_ip(container_id)
    port = hc.get("port", 8080)

    if hc["type"] == "http":
        healthy = await probe_http(ip, port, hc.get("path", "/health"))
    else:
        healthy = await probe_tcp(ip, port)

    pod_id = pod["id"]
    now = datetime.now(timezone.utc).isoformat()

    if healthy:
        async with get_db() as db:
            await db.execute(
                "UPDATE pods SET is_ready = 1, health_check_failures = 0, updated_at = ? WHERE id = ?",
                (now, pod_id),
            )
            await db.commit()
    else:
        new_failures = pod["health_check_failures"] + 1
        threshold = hc.get("failure_threshold", 3)

        if new_failures >= threshold:
            await restart_pod(pod)
            async with get_db() as db:
                await db.execute(
                    "UPDATE pods SET health_check_failures = 0, updated_at = ? WHERE id = ?",
                    (now, pod_id),
                )
                await db.commit()
        else:
            async with get_db() as db:
                await db.execute(
                    "UPDATE pods SET is_ready = 0, health_check_failures = ?, updated_at = ? WHERE id = ?",
                    (new_failures, now, pod_id),
                )
                await db.commit()


async def restart_pod(pod: dict):
    now = datetime.now(timezone.utc).isoformat()
    container_id = pod["container_id"]
    new_container_id = await docker_mgr.restart_container(container_id)
    async with get_db() as db:
        await db.execute(
            """UPDATE pods SET container_id = ?, restart_count = restart_count + 1,
               is_ready = 1, health_check_failures = 0, updated_at = ? WHERE id = ?""",
            (new_container_id, now, pod["id"]),
        )
        await db.commit()
    await emit_event(
        "HealthCheck", "Restarted", "Pod", pod["id"],
        f"Pod {pod['name']} restarted after health check failure (restarts: {pod['restart_count'] + 1})",
    )


async def health_check_loop():
    """Background loop that probes Running pods. Handles cancellation gracefully."""
    while True:
        try:
            async with get_db() as db:
                cursor = await db.execute(
                    "SELECT * FROM pods WHERE phase = 'Running' AND health_check IS NOT NULL"
                )
                pods = [dict(r) for r in await cursor.fetchall()]
            for pod in pods:
                hc = json.loads(pod["health_check"]) if isinstance(pod["health_check"], str) else pod["health_check"]
                if not hc:
                    continue
                created = pod["created_at"]
                initial_delay = hc.get("initial_delay_seconds", 5)
                created_dt = datetime.fromisoformat(created)
                if (datetime.now(timezone.utc) - created_dt).total_seconds() < initial_delay:
                    continue
                await check_pod(pod)
        except asyncio.CancelledError:
            logger.info("Health checker shutting down")
            return
        except Exception as e:
            logger.warning("Health checker error: %s", e)

        try:
            await asyncio.sleep(settings.health_check_interval)
        except asyncio.CancelledError:
            logger.info("Health checker shutting down during sleep")
            return
