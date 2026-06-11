import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone

from app.config import settings
from app.database import get_db

logger = logging.getLogger(__name__)


async def reconcile_replica_set(rs: dict):
    """Ensure desired replica count matches actual pod count."""
    rs_id = rs["id"]
    desired = rs["replicas"]

    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM pods WHERE replica_set_id = ? AND phase NOT IN ('Terminating', 'Failed')",
            (rs_id,),
        )
        pods = [dict(r) for r in await cursor.fetchall()]

    current = len(pods)
    if current == desired:
        return

    now = datetime.now(timezone.utc).isoformat()
    template = json.loads(rs["pod_template"]) if isinstance(rs["pod_template"], str) else rs["pod_template"]
    labels = json.loads(rs["labels"]) if isinstance(rs["labels"], str) else rs["labels"]

    if current < desired:
        async with get_db() as db:
            for _ in range(desired - current):
                pod_id = str(uuid.uuid4())
                name = f"{rs['name']}-{pod_id[:8]}"
                await db.execute(
                    """INSERT INTO pods (id, name, namespace, image, command, env, cpu_request, memory_request,
                       node_selector, tolerations, affinity, health_check, labels, replica_set_id, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        pod_id, name, rs["namespace"],
                        template.get("image", "nginx"),
                        json.dumps(template.get("command", [])),
                        json.dumps(template.get("env", {})),
                        template.get("cpu_request", 100),
                        template.get("memory_request", 128),
                        json.dumps(template.get("node_selector", {})),
                        json.dumps(template.get("tolerations", [])),
                        json.dumps(template.get("affinity", {})),
                        json.dumps(template.get("health_check")),
                        json.dumps(labels),
                        rs_id, now, now,
                    ),
                )
            await db.commit()
    elif current > desired:
        sorted_pods = sorted(pods, key=lambda p: p["created_at"], reverse=True)
        to_remove = sorted_pods[: current - desired]
        async with get_db() as db:
            for pod in to_remove:
                if pod["node_id"]:
                    await db.execute(
                        """UPDATE nodes SET cpu_allocated = cpu_allocated - ?, memory_allocated = memory_allocated - ?
                           WHERE id = ?""",
                        (pod["cpu_request"], pod["memory_request"], pod["node_id"]),
                    )
                await db.execute(
                    "UPDATE pods SET phase = 'Terminating', updated_at = ? WHERE id = ?", (now, pod["id"])
                )
            await db.commit()


async def replica_set_reconcile_loop():
    """Background loop that reconciles replica sets."""
    while True:
        try:
            async with get_db() as db:
                cursor = await db.execute("SELECT * FROM replica_sets")
                rsets = [dict(r) for r in await cursor.fetchall()]
            for rs in rsets:
                await reconcile_replica_set(rs)
        except asyncio.CancelledError:
            logger.info("ReplicaSet controller shutting down")
            return
        except Exception as e:
            logger.warning("ReplicaSet controller error: %s", e)

        try:
            await asyncio.sleep(settings.replica_set_interval)
        except asyncio.CancelledError:
            logger.info("ReplicaSet controller shutting down during sleep")
            return
