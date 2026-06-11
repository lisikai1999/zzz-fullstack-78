import json
from datetime import datetime, timezone

from app.database import get_db
from app.routers.ws import broadcast


async def emit_event(
    type: str,
    reason: str,
    object_kind: str | None = None,
    object_id: str | None = None,
    message: str | None = None,
    details: dict | None = None,
):
    now = datetime.now(timezone.utc).isoformat()
    event_data = {
        "timestamp": now,
        "type": type,
        "reason": reason,
        "object_kind": object_kind,
        "object_id": object_id,
        "message": message,
        "details": details or {},
    }
    async with get_db() as db:
        await db.execute(
            """INSERT INTO events (timestamp, type, reason, object_kind, object_id, message, details)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (now, type, reason, object_kind, object_id, message, json.dumps(details or {})),
        )
        await db.commit()
    await broadcast(event_data)
