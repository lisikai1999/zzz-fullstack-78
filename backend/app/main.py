import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    from app.scheduler.loop import scheduler_loop
    from app.controllers.health_checker import health_check_loop
    from app.controllers.hpa_controller import hpa_loop
    from app.controllers.endpoint_controller import endpoint_sync_loop
    from app.controllers.replica_set_controller import replica_set_reconcile_loop

    tasks = [
        asyncio.create_task(scheduler_loop(), name="scheduler"),
        asyncio.create_task(health_check_loop(), name="health-checker"),
        asyncio.create_task(hpa_loop(), name="hpa-controller"),
        asyncio.create_task(endpoint_sync_loop(), name="endpoint-controller"),
        asyncio.create_task(replica_set_reconcile_loop(), name="replicaset-controller"),
    ]
    yield
    # Graceful shutdown: cancel and give tasks up to 5s to finish in-flight DB writes
    logger.info("Shutting down background controllers...")
    for t in tasks:
        t.cancel()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for t, r in zip(tasks, results):
        if isinstance(r, Exception) and not isinstance(r, asyncio.CancelledError):
            logger.error("Task %s raised during shutdown: %s", t.get_name(), r)


app = FastAPI(title="Mini Scheduler", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.routers import nodes, pods, services, replica_sets, hpa, events, ws  # noqa: E402

app.include_router(nodes.router, prefix="/api/v1")
app.include_router(pods.router, prefix="/api/v1")
app.include_router(services.router, prefix="/api/v1")
app.include_router(replica_sets.router, prefix="/api/v1")
app.include_router(hpa.router, prefix="/api/v1")
app.include_router(events.router, prefix="/api/v1")
app.include_router(ws.router, prefix="/api/v1")


@app.get("/api/v1/cluster/status")
async def cluster_status():
    from app.database import get_db

    async with get_db() as db:
        nodes_cur = await db.execute("SELECT COUNT(*) as cnt FROM nodes")
        pods_cur = await db.execute("SELECT COUNT(*) as cnt FROM pods WHERE phase != 'Terminating'")
        running_cur = await db.execute("SELECT COUNT(*) as cnt FROM pods WHERE phase = 'Running'")
        nodes_count = (await nodes_cur.fetchone())["cnt"]
        pods_count = (await pods_cur.fetchone())["cnt"]
        running_count = (await running_cur.fetchone())["cnt"]

        cap_cur = await db.execute(
            "SELECT COALESCE(SUM(cpu_capacity),0) as cpu, COALESCE(SUM(memory_capacity),0) as mem FROM nodes"
        )
        cap = await cap_cur.fetchone()
        alloc_cur = await db.execute(
            "SELECT COALESCE(SUM(cpu_allocated),0) as cpu, COALESCE(SUM(memory_allocated),0) as mem FROM nodes"
        )
        alloc = await alloc_cur.fetchone()

        return {
            "nodes": nodes_count,
            "total_pods": pods_count,
            "running_pods": running_count,
            "cpu_capacity": cap["cpu"],
            "cpu_allocated": alloc["cpu"],
            "memory_capacity": cap["mem"],
            "memory_allocated": alloc["mem"],
        }
