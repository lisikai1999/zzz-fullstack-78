import asyncio
import json
import logging
import math
from datetime import datetime, timezone

from app.config import settings
from app.database import get_db
from app.utils.events import emit_event
from app.utils.metrics import simulated_cpu_usage
from app.docker_runtime.manager import DockerManager

logger = logging.getLogger(__name__)
docker_mgr = DockerManager()


async def get_pod_cpu_usage(pod: dict) -> float:
    """Get CPU usage in millicores for a pod."""
    container_id = pod.get("container_id", "")
    if container_id and not container_id.startswith("sim-"):
        stats = await docker_mgr.get_stats(container_id)
        return stats["cpu_percent"] / 100.0 * pod["cpu_request"]
    return simulated_cpu_usage(pod["cpu_request"], pod_id=pod.get("id", ""), created_at=pod.get("created_at", ""))


async def reconcile_hpa(hpa: dict):
    now = datetime.now(timezone.utc)

    last_scale = hpa["last_scale_time"]
    if last_scale:
        last_dt = datetime.fromisoformat(last_scale)
        elapsed = (now - last_dt).total_seconds()
        if elapsed < hpa["cooldown_seconds"]:
            return

    rs_id = hpa["target_replica_set_id"]
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM replica_sets WHERE id = ?", (rs_id,))
        rs = await cursor.fetchone()
        if not rs:
            return

        cursor = await db.execute(
            "SELECT * FROM pods WHERE replica_set_id = ? AND phase IN ('Running', 'Pending', 'Scheduled')",
            (rs_id,),
        )
        pods = [dict(r) for r in await cursor.fetchall()]

    current_replicas = len(pods)
    if current_replicas == 0:
        return

    running_pods = [p for p in pods if p["phase"] == "Running"]
    if not running_pods:
        return

    total_usage = 0.0
    for p in running_pods:
        total_usage += await get_pod_cpu_usage(p)

    total_request = sum(p["cpu_request"] for p in running_pods)
    current_utilization = (total_usage / total_request * 100) if total_request > 0 else 0

    target_util = hpa["target_cpu_utilization"]
    desired = math.ceil(current_replicas * (current_utilization / target_util))
    desired = max(hpa["min_replicas"], min(hpa["max_replicas"], desired))

    now_iso = now.isoformat()
    async with get_db() as db:
        await db.execute(
            "UPDATE hpa SET current_replicas = ?, desired_replicas = ?, updated_at = ? WHERE id = ?",
            (current_replicas, desired, now_iso, hpa["id"]),
        )
        await db.commit()

    if desired == current_replicas:
        return

    if desired > current_replicas:
        scale_count = desired - current_replicas
        await scale_up(rs, scale_count, rs_id)
        direction = "ScaledUp"
    else:
        scale_count = current_replicas - desired
        await scale_down(pods, scale_count)
        direction = "ScaledDown"

    async with get_db() as db:
        await db.execute(
            "UPDATE hpa SET last_scale_time = ?, updated_at = ? WHERE id = ?",
            (now_iso, now_iso, hpa["id"]),
        )
        await db.commit()

    await emit_event(
        "Scaling", direction, "HPA", hpa["id"],
        f"HPA {hpa['name']}: {direction} from {current_replicas} to {desired} "
        f"(utilization: {current_utilization:.1f}%, target: {target_util}%)",
        details={
            "from_replicas": current_replicas,
            "to_replicas": desired,
            "current_utilization": round(current_utilization, 1),
            "target_utilization": target_util,
        },
    )


async def scale_up(rs: dict, count: int, rs_id: str):
    """Create new pods from the replica set template."""
    import uuid
    template = json.loads(rs["pod_template"]) if isinstance(rs["pod_template"], str) else rs["pod_template"]
    labels = json.loads(rs["labels"]) if isinstance(rs["labels"], str) else rs["labels"]
    now = datetime.now(timezone.utc).isoformat()

    async with get_db() as db:
        for i in range(count):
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


async def scale_down(pods: list[dict], count: int):
    """Delete the newest pods."""
    sorted_pods = sorted(pods, key=lambda p: p["created_at"], reverse=True)
    to_delete = sorted_pods[:count]
    now = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        for pod in to_delete:
            if pod["node_id"]:
                await db.execute(
                    """UPDATE nodes SET cpu_allocated = cpu_allocated - ?, memory_allocated = memory_allocated - ?
                       WHERE id = ?""",
                    (pod["cpu_request"], pod["memory_request"], pod["node_id"]),
                )
            await db.execute(
                "UPDATE pods SET phase = 'Terminating', updated_at = ? WHERE id = ?", (now, pod["id"])
            )
            if pod.get("container_id"):
                await docker_mgr.remove_container(pod["container_id"])
        await db.commit()


async def hpa_loop():
    """Background loop for HPA reconciliation."""
    while True:
        try:
            async with get_db() as db:
                cursor = await db.execute("SELECT * FROM hpa")
                hpas = [dict(r) for r in await cursor.fetchall()]
            for hpa in hpas:
                await reconcile_hpa(hpa)
        except asyncio.CancelledError:
            logger.info("HPA controller shutting down")
            return
        except Exception as e:
            logger.warning("HPA controller error: %s", e)

        try:
            await asyncio.sleep(settings.hpa_interval)
        except asyncio.CancelledError:
            logger.info("HPA controller shutting down during sleep")
            return
