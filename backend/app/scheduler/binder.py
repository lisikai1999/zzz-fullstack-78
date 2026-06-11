import json
from datetime import datetime, timezone

from app.database import get_db
from app.docker_runtime.manager import DockerManager
from app.utils.events import emit_event

docker_mgr = DockerManager()


async def bind_pod(pod_id: str, node_id: str):
    """Bind a pod to a node: update DB, create container, mark Running."""
    now = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM pods WHERE id = ?", (pod_id,))
        pod = await cursor.fetchone()
        cursor = await db.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
        node = await cursor.fetchone()

        await db.execute(
            """UPDATE nodes SET cpu_allocated = cpu_allocated + ?, memory_allocated = memory_allocated + ?, updated_at = ?
               WHERE id = ?""",
            (pod["cpu_request"], pod["memory_request"], now, node_id),
        )
        await db.execute(
            "UPDATE pods SET node_id = ?, phase = 'Scheduled', last_scheduled_at = ?, updated_at = ? WHERE id = ?",
            (node_id, now, now, pod_id),
        )
        await db.commit()

        container_id = None
        if not node["is_simulated"]:
            container_id = await docker_mgr.create_container(pod)
        else:
            container_id = f"sim-{pod_id[:8]}"

        await db.execute(
            "UPDATE pods SET phase = 'Running', container_id = ?, is_ready = 1, updated_at = ? WHERE id = ?",
            (container_id, now, pod_id),
        )
        await db.commit()

    await emit_event(
        type="SchedulingDecision",
        reason="Bound",
        object_kind="Pod",
        object_id=pod_id,
        message=f"Pod bound to node {node['name']}",
        details={"node_id": node_id, "container_id": container_id},
    )
