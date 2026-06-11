import asyncio
import json
import logging
from datetime import datetime, timezone

from app.config import settings
from app.database import get_db
from app.docker_runtime.manager import DockerManager

logger = logging.getLogger(__name__)
docker_mgr = DockerManager()


async def compute_endpoints(service: dict) -> list[dict]:
    """Find ready pods matching service selector and build endpoint list."""
    selector = json.loads(service["selector"]) if isinstance(service["selector"], str) else service["selector"]

    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM pods WHERE phase = 'Running' AND is_ready = 1"
        )
        all_ready_pods = [dict(r) for r in await cursor.fetchall()]

    endpoints = []
    target_port = service["target_port"]

    for pod in all_ready_pods:
        labels = json.loads(pod["labels"]) if isinstance(pod["labels"], str) else pod["labels"]
        if all(labels.get(k) == v for k, v in selector.items()):
            container_id = pod.get("container_id", "")
            ip = await docker_mgr.get_container_ip(container_id)
            endpoints.append({"pod_id": pod["id"], "ip": ip, "port": target_port})

    return endpoints


async def endpoint_sync_loop():
    """Background loop that syncs service endpoints."""
    while True:
        try:
            async with get_db() as db:
                cursor = await db.execute("SELECT * FROM services")
                services = [dict(r) for r in await cursor.fetchall()]

            for svc in services:
                endpoints = await compute_endpoints(svc)
                now = datetime.now(timezone.utc).isoformat()
                async with get_db() as db:
                    await db.execute(
                        "UPDATE services SET endpoints = ?, updated_at = ? WHERE id = ?",
                        (json.dumps(endpoints), now, svc["id"]),
                    )
                    await db.commit()
        except asyncio.CancelledError:
            logger.info("Endpoint controller shutting down")
            return
        except Exception as e:
            logger.warning("Endpoint controller error: %s", e)

        try:
            await asyncio.sleep(settings.endpoint_sync_interval)
        except asyncio.CancelledError:
            logger.info("Endpoint controller shutting down during sleep")
            return
