import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.database import get_db
from app.models.replica_set import ReplicaSetCreate, ReplicaSetUpdate, ReplicaSetResponse

router = APIRouter(prefix="/replicasets", tags=["replicasets"])


def _row_to_response(row) -> ReplicaSetResponse:
    return ReplicaSetResponse(
        id=row["id"],
        name=row["name"],
        namespace=row["namespace"],
        replicas=row["replicas"],
        pod_template=json.loads(row["pod_template"]),
        labels=json.loads(row["labels"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("", response_model=list[ReplicaSetResponse])
async def list_replica_sets():
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM replica_sets ORDER BY created_at")
        rows = await cursor.fetchall()
        return [_row_to_response(r) for r in rows]


@router.post("", response_model=ReplicaSetResponse, status_code=201)
async def create_replica_set(body: ReplicaSetCreate):
    rs_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        await db.execute(
            """INSERT INTO replica_sets (id, name, namespace, replicas, pod_template, labels, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (rs_id, body.name, body.namespace, body.replicas, json.dumps(body.pod_template), json.dumps(body.labels), now, now),
        )
        await db.commit()
        cursor = await db.execute("SELECT * FROM replica_sets WHERE id = ?", (rs_id,))
        return _row_to_response(await cursor.fetchone())


@router.get("/{rs_id}", response_model=ReplicaSetResponse)
async def get_replica_set(rs_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM replica_sets WHERE id = ?", (rs_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "ReplicaSet not found")
        return _row_to_response(row)


@router.patch("/{rs_id}", response_model=ReplicaSetResponse)
async def update_replica_set(rs_id: str, body: ReplicaSetUpdate):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM replica_sets WHERE id = ?", (rs_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "ReplicaSet not found")
        now = datetime.now(timezone.utc).isoformat()
        if body.replicas is not None:
            await db.execute(
                "UPDATE replica_sets SET replicas = ?, updated_at = ? WHERE id = ?",
                (body.replicas, now, rs_id),
            )
            await db.commit()
        cursor = await db.execute("SELECT * FROM replica_sets WHERE id = ?", (rs_id,))
        return _row_to_response(await cursor.fetchone())


@router.delete("/{rs_id}", status_code=204)
async def delete_replica_set(rs_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM replica_sets WHERE id = ?", (rs_id,))
        if not await cursor.fetchone():
            raise HTTPException(404, "ReplicaSet not found")
        await db.execute(
            "UPDATE pods SET phase = 'Terminating' WHERE replica_set_id = ?", (rs_id,)
        )
        await db.execute("DELETE FROM replica_sets WHERE id = ?", (rs_id,))
        await db.commit()
