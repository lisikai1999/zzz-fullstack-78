import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.database import get_db
from app.models.node import NodeCreate, NodeUpdate, NodeResponse

router = APIRouter(prefix="/nodes", tags=["nodes"])


def _row_to_response(row) -> NodeResponse:
    return NodeResponse(
        id=row["id"],
        name=row["name"],
        cpu_capacity=row["cpu_capacity"],
        memory_capacity=row["memory_capacity"],
        cpu_allocated=row["cpu_allocated"],
        memory_allocated=row["memory_allocated"],
        labels=json.loads(row["labels"]),
        taints=json.loads(row["taints"]),
        status=row["status"],
        is_simulated=bool(row["is_simulated"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("", response_model=list[NodeResponse])
async def list_nodes():
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM nodes ORDER BY created_at")
        rows = await cursor.fetchall()
        return [_row_to_response(r) for r in rows]


@router.post("", response_model=NodeResponse, status_code=201)
async def create_node(body: NodeCreate):
    node_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        await db.execute(
            """INSERT INTO nodes (id, name, cpu_capacity, memory_capacity, labels, taints, is_simulated, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                node_id,
                body.name,
                body.cpu_capacity,
                body.memory_capacity,
                json.dumps(body.labels),
                json.dumps([t.model_dump() for t in body.taints]),
                int(body.is_simulated),
                now,
                now,
            ),
        )
        await db.commit()
        cursor = await db.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
        row = await cursor.fetchone()
        return _row_to_response(row)


@router.get("/{node_id}", response_model=NodeResponse)
async def get_node(node_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "Node not found")
        return _row_to_response(row)


@router.patch("/{node_id}", response_model=NodeResponse)
async def update_node(node_id: str, body: NodeUpdate):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "Node not found")

        now = datetime.now(timezone.utc).isoformat()
        updates = []
        params = []
        if body.labels is not None:
            updates.append("labels = ?")
            params.append(json.dumps(body.labels))
        if body.taints is not None:
            updates.append("taints = ?")
            params.append(json.dumps([t.model_dump() for t in body.taints]))
        if body.status is not None:
            updates.append("status = ?")
            params.append(body.status)
        if not updates:
            return _row_to_response(row)

        updates.append("updated_at = ?")
        params.append(now)
        params.append(node_id)
        await db.execute(
            f"UPDATE nodes SET {', '.join(updates)} WHERE id = ?", params
        )
        await db.commit()
        cursor = await db.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
        return _row_to_response(await cursor.fetchone())


@router.delete("/{node_id}", status_code=204)
async def delete_node(node_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
        if not await cursor.fetchone():
            raise HTTPException(404, "Node not found")
        await db.execute(
            "UPDATE pods SET phase = 'Pending', node_id = NULL WHERE node_id = ?",
            (node_id,),
        )
        await db.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
        await db.commit()


@router.get("/{node_id}/pods")
async def list_node_pods(node_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
        if not await cursor.fetchone():
            raise HTTPException(404, "Node not found")
        cursor = await db.execute(
            "SELECT * FROM pods WHERE node_id = ? ORDER BY created_at", (node_id,)
        )
        rows = await cursor.fetchall()
        from app.routers.pods import _row_to_response as pod_row
        return [pod_row(r) for r in rows]
