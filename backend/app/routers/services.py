import asyncio
import json
import uuid
from datetime import datetime, timezone

import aiohttp
from fastapi import APIRouter, HTTPException, Request, Response

from app.database import get_db
from app.models.service import ServiceCreate, ServiceResponse

router = APIRouter(prefix="/services", tags=["services"])


def _row_to_response(row) -> ServiceResponse:
    return ServiceResponse(
        id=row["id"],
        name=row["name"],
        namespace=row["namespace"],
        selector=json.loads(row["selector"]),
        port=row["port"],
        target_port=row["target_port"],
        endpoints=json.loads(row["endpoints"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("", response_model=list[ServiceResponse])
async def list_services():
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM services ORDER BY created_at")
        rows = await cursor.fetchall()
        return [_row_to_response(r) for r in rows]


@router.post("", response_model=ServiceResponse, status_code=201)
async def create_service(body: ServiceCreate):
    svc_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    async with get_db() as db:
        await db.execute(
            """INSERT INTO services (id, name, namespace, selector, port, target_port, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (svc_id, body.name, body.namespace, json.dumps(body.selector), body.port, body.target_port, now, now),
        )
        await db.commit()
        cursor = await db.execute("SELECT * FROM services WHERE id = ?", (svc_id,))
        return _row_to_response(await cursor.fetchone())


@router.get("/{service_id}", response_model=ServiceResponse)
async def get_service(service_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM services WHERE id = ?", (service_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "Service not found")
        return _row_to_response(row)


@router.delete("/{service_id}", status_code=204)
async def delete_service(service_id: str):
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM services WHERE id = ?", (service_id,))
        if not await cursor.fetchone():
            raise HTTPException(404, "Service not found")
        await db.execute("DELETE FROM services WHERE id = ?", (service_id,))
        await db.commit()


@router.get("/{service_id}/proxy")
async def proxy_get(service_id: str, request: Request):
    """Round-robin proxy: forwards GET request to a backend pod endpoint."""
    return await _proxy_forward(service_id, "GET", request)


@router.post("/{service_id}/proxy")
async def proxy_post(service_id: str, request: Request):
    """Round-robin proxy: forwards POST request to a backend pod endpoint."""
    return await _proxy_forward(service_id, "POST", request)


async def _proxy_forward(service_id: str, method: str, request: Request) -> Response:
    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM services WHERE id = ?", (service_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "Service not found")
        endpoints = json.loads(row["endpoints"])
        if not endpoints:
            raise HTTPException(503, "No available endpoints")
        idx = row["rr_index"] % len(endpoints)
        target = endpoints[idx]
        await db.execute(
            "UPDATE services SET rr_index = ? WHERE id = ?", (row["rr_index"] + 1, service_id)
        )
        await db.commit()

    # Build upstream URL — forward path after /proxy if any
    target_url = f"http://{target['ip']}:{target['port']}"
    # Forward query string
    if request.url.query:
        target_url += f"?{request.url.query}"

    body = await request.body()
    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in ("host", "content-length", "transfer-encoding")
    }

    try:
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.request(method, target_url, headers=headers, data=body) as upstream:
                resp_body = await upstream.read()
                resp_headers = dict(upstream.headers)
                resp_headers.pop("transfer-encoding", None)
                resp_headers.pop("Transfer-Encoding", None)
                return Response(
                    content=resp_body,
                    status_code=upstream.status,
                    headers=resp_headers,
                    media_type=resp_headers.get("content-type", "application/octet-stream"),
                )
    except aiohttp.ClientError as e:
        raise HTTPException(502, f"Upstream error: {e}")
    except asyncio.TimeoutError:
        raise HTTPException(504, "Upstream timeout")
