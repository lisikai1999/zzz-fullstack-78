import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from app.database import get_db
from app.models.pod import PodCreate, PodResponse

router = APIRouter(prefix="/pods", tags=["pods"])


def _row_to_response(row) -> PodResponse:
    affinity_raw = json.loads(row["affinity"]) if row["affinity"] else None
    health_raw = json.loads(row["health_check"]) if row["health_check"] else None
    return PodResponse(
        id=row["id"],
        name=row["name"],
        namespace=row["namespace"],
        image=row["image"],
        command=json.loads(row["command"]),
        env=json.loads(row["env"]),
        cpu_request=row["cpu_request"],
        memory_request=row["memory_request"],
        node_selector=json.loads(row["node_selector"]),
        tolerations=json.loads(row["tolerations"]),
        affinity=affinity_raw if affinity_raw else None,
        node_id=row["node_id"],
        phase=row["phase"],
        container_id=row["container_id"],
        restart_count=row["restart_count"],
        replica_set_id=row["replica_set_id"],
        health_check=health_raw,
        is_ready=bool(row["is_ready"]),
        labels=json.loads(row["labels"]),
        last_scheduled_at=row["last_scheduled_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("", response_model=list[PodResponse])
async def list_pods(
    phase: str | None = Query(None),
    namespace: str | None = Query(None),
):
    async with get_db() as db:
        query = "SELECT * FROM pods WHERE 1=1"
        params: list = []
        if phase:
            query += " AND phase = ?"
            params.append(phase)
        if namespace:
            query += " AND namespace = ?"
            params.append(namespace)
        query += " ORDER BY created_at"
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return [_row_to_response(r) for r in rows]


@router.post("", response_model=PodResponse, status_code=201)
async def create_pod(body: PodCreate):
    pod_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        await db.execute(
            """INSERT INTO pods (id, name, namespace, image, command, env, cpu_request, memory_request,
               node_selector, tolerations, affinity, health_check, labels, replica_set_id, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                pod_id,
                body.name,
                body.namespace,
                body.image,
                json.dumps(body.command),
                json.dumps(body.env),
                body.cpu_request,
                body.memory_request,
                json.dumps(body.node_selector),
                json.dumps([t.model_dump() for t in body.tolerations]),
                json.dumps(body.affinity.model_dump() if body.affinity else {}),
                json.dumps(body.health_check.model_dump() if body.health_check else None),
                json.dumps(body.labels),
                body.replica_set_id,
                now,
                now,
            ),
        )
        await db.commit()
        cursor = await db.execute("SELECT * FROM pods WHERE id = ?", (pod_id,))
        return _row_to_response(await cursor.fetchone())


@router.get("/{pod_id}", response_model=PodResponse)
async def get_pod(pod_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM pods WHERE id = ?", (pod_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "Pod not found")
        return _row_to_response(row)


@router.delete("/{pod_id}", status_code=204)
async def delete_pod(pod_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM pods WHERE id = ?", (pod_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "Pod not found")
        if row["node_id"]:
            await db.execute(
                """UPDATE nodes SET cpu_allocated = cpu_allocated - ?, memory_allocated = memory_allocated - ?
                   WHERE id = ?""",
                (row["cpu_request"], row["memory_request"], row["node_id"]),
            )
        await db.execute(
            "UPDATE pods SET phase = 'Terminating', updated_at = ? WHERE id = ?",
            (datetime.now(timezone.utc).isoformat(), pod_id),
        )
        await db.commit()
