import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.database import get_db
from app.models.hpa import HPACreate, HPAUpdate, HPAResponse

router = APIRouter(prefix="/hpa", tags=["hpa"])


def _row_to_response(row) -> HPAResponse:
    return HPAResponse(
        id=row["id"],
        name=row["name"],
        namespace=row["namespace"],
        target_replica_set_id=row["target_replica_set_id"],
        min_replicas=row["min_replicas"],
        max_replicas=row["max_replicas"],
        target_cpu_utilization=row["target_cpu_utilization"],
        current_replicas=row["current_replicas"],
        desired_replicas=row["desired_replicas"],
        last_scale_time=row["last_scale_time"],
        cooldown_seconds=row["cooldown_seconds"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("", response_model=list[HPAResponse])
async def list_hpa():
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM hpa ORDER BY created_at")
        rows = await cursor.fetchall()
        return [_row_to_response(r) for r in rows]


@router.post("", response_model=HPAResponse, status_code=201)
async def create_hpa(body: HPACreate):
    hpa_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        await db.execute(
            """INSERT INTO hpa (id, name, namespace, target_replica_set_id, min_replicas, max_replicas,
               target_cpu_utilization, cooldown_seconds, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (hpa_id, body.name, body.namespace, body.target_replica_set_id,
             body.min_replicas, body.max_replicas, body.target_cpu_utilization,
             body.cooldown_seconds, now, now),
        )
        await db.commit()
        cursor = await db.execute("SELECT * FROM hpa WHERE id = ?", (hpa_id,))
        return _row_to_response(await cursor.fetchone())


@router.get("/{hpa_id}", response_model=HPAResponse)
async def get_hpa(hpa_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM hpa WHERE id = ?", (hpa_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "HPA not found")
        return _row_to_response(row)


@router.patch("/{hpa_id}", response_model=HPAResponse)
async def update_hpa(hpa_id: str, body: HPAUpdate):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM hpa WHERE id = ?", (hpa_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "HPA not found")
        now = datetime.now(timezone.utc).isoformat()
        updates = []
        params = []
        for field in ["min_replicas", "max_replicas", "target_cpu_utilization", "cooldown_seconds"]:
            val = getattr(body, field)
            if val is not None:
                updates.append(f"{field} = ?")
                params.append(val)
        if updates:
            updates.append("updated_at = ?")
            params.append(now)
            params.append(hpa_id)
            await db.execute(f"UPDATE hpa SET {', '.join(updates)} WHERE id = ?", params)
            await db.commit()
        cursor = await db.execute("SELECT * FROM hpa WHERE id = ?", (hpa_id,))
        return _row_to_response(await cursor.fetchone())


@router.delete("/{hpa_id}", status_code=204)
async def delete_hpa(hpa_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM hpa WHERE id = ?", (hpa_id,))
        if not await cursor.fetchone():
            raise HTTPException(404, "HPA not found")
        await db.execute("DELETE FROM hpa WHERE id = ?", (hpa_id,))
        await db.commit()
