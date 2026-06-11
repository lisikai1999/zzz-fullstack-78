import json
from fastapi import APIRouter, Query

from app.database import get_db
from app.models.event import EventResponse, SchedulingDecisionResponse

router = APIRouter(tags=["events"])


@router.get("/events", response_model=list[EventResponse])
async def list_events(
    type: str | None = Query(None),
    object_kind: str | None = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
):
    async with get_db() as db:
        query = "SELECT * FROM events WHERE 1=1"
        params: list = []
        if type:
            query += " AND type = ?"
            params.append(type)
        if object_kind:
            query += " AND object_kind = ?"
            params.append(object_kind)
        query += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return [
            EventResponse(
                id=r["id"],
                timestamp=r["timestamp"],
                type=r["type"],
                reason=r["reason"],
                object_kind=r["object_kind"],
                object_id=r["object_id"],
                message=r["message"],
                details=json.loads(r["details"]),
            )
            for r in rows
        ]


@router.get("/scheduling-decisions", response_model=list[SchedulingDecisionResponse])
async def list_scheduling_decisions(limit: int = Query(20, le=100)):
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT * FROM scheduling_decisions ORDER BY id DESC LIMIT ?", (limit,)
        )
        rows = await cursor.fetchall()
        return [
            SchedulingDecisionResponse(
                id=r["id"],
                pod_id=r["pod_id"],
                timestamp=r["timestamp"],
                filter_results=json.loads(r["filter_results"]),
                score_results=json.loads(r["score_results"]),
                selected_node_id=r["selected_node_id"],
                outcome=r["outcome"],
            )
            for r in rows
        ]


@router.get("/scheduling-decisions/{decision_id}", response_model=SchedulingDecisionResponse)
async def get_scheduling_decision(decision_id: int):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM scheduling_decisions WHERE id = ?", (decision_id,))
        r = await cursor.fetchone()
        if not r:
            from fastapi import HTTPException
            raise HTTPException(404, "Decision not found")
        return SchedulingDecisionResponse(
            id=r["id"],
            pod_id=r["pod_id"],
            timestamp=r["timestamp"],
            filter_results=json.loads(r["filter_results"]),
            score_results=json.loads(r["score_results"]),
            selected_node_id=r["selected_node_id"],
            outcome=r["outcome"],
        )
