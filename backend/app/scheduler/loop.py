import asyncio
import json
import logging
from datetime import datetime, timezone

from app.config import settings
from app.database import get_db
from app.scheduler.filters import filter_resource_fits, filter_node_selector, filter_taints_tolerations
from app.scheduler.scorers import score_least_requested, score_affinity
from app.scheduler.binder import bind_pod
from app.utils.events import emit_event

logger = logging.getLogger(__name__)


async def schedule_pod(pod: dict) -> dict:
    """Run the full scheduling pipeline for a single pod."""
    now = datetime.now(timezone.utc).isoformat()

    async with get_db() as db:
        cursor = await db.execute("SELECT * FROM nodes WHERE status = 'Ready'")
        all_nodes = [dict(r) for r in await cursor.fetchall()]

    if not all_nodes:
        decision = {
            "pod_id": pod["id"],
            "timestamp": now,
            "filter_results": [],
            "score_results": [],
            "selected_node_id": None,
            "outcome": "FailedScheduling",
        }
        await _record_decision(decision)
        await emit_event("SchedulingDecision", "FailedScheduling", "Pod", pod["id"], "No nodes available")
        return decision

    # Run filters
    all_filter_results = []
    candidates = all_nodes[:]

    for filter_fn in [filter_resource_fits, filter_node_selector, filter_taints_tolerations]:
        results = filter_fn(candidates, pod)
        all_filter_results.extend(results)
        passed_ids = {r["node_id"] for r in results if r["passed"]}
        candidates = [n for n in candidates if n["id"] in passed_ids]

    if not candidates:
        decision = {
            "pod_id": pod["id"],
            "timestamp": now,
            "filter_results": all_filter_results,
            "score_results": [],
            "selected_node_id": None,
            "outcome": "FailedScheduling",
        }
        await _record_decision(decision)
        await emit_event(
            "SchedulingDecision", "FailedScheduling", "Pod", pod["id"],
            "No nodes passed filters",
            details={"filter_results": all_filter_results},
        )
        return decision

    # Score candidates
    score_results = []
    async with get_db() as db:
        for node in candidates:
            cursor = await db.execute(
                "SELECT * FROM pods WHERE node_id = ? AND phase = 'Running'", (node["id"],)
            )
            pods_on_node = [dict(r) for r in await cursor.fetchall()]

            lr = score_least_requested(node, pod)
            af = score_affinity(node, pod, pods_on_node)
            total = lr["score"] * settings.weight_least_requested + af["score"] * settings.weight_affinity

            score_results.append({
                "node_id": node["id"],
                "node_name": node["name"],
                "total_score": round(total, 2),
                "breakdown": {"least_requested": lr, "affinity": af},
            })

    score_results.sort(key=lambda x: x["total_score"], reverse=True)
    best = score_results[0]

    decision = {
        "pod_id": pod["id"],
        "timestamp": now,
        "filter_results": all_filter_results,
        "score_results": score_results,
        "selected_node_id": best["node_id"],
        "outcome": "Bound",
    }
    await _record_decision(decision)
    await bind_pod(pod["id"], best["node_id"])
    return decision


async def _record_decision(decision: dict):
    async with get_db() as db:
        await db.execute(
            """INSERT INTO scheduling_decisions (pod_id, timestamp, filter_results, score_results, selected_node_id, outcome)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                decision["pod_id"],
                decision["timestamp"],
                json.dumps(decision["filter_results"]),
                json.dumps(decision["score_results"]),
                decision["selected_node_id"],
                decision["outcome"],
            ),
        )
        await db.commit()


async def scheduler_loop():
    """Background loop that watches for Pending pods and schedules them."""
    while True:
        try:
            async with get_db() as db:
                cursor = await db.execute(
                    "SELECT * FROM pods WHERE phase = 'Pending' ORDER BY created_at"
                )
                pending = [dict(r) for r in await cursor.fetchall()]

            for pod in pending:
                await schedule_pod(pod)
        except asyncio.CancelledError:
            logger.info("Scheduler shutting down, finishing in-flight work")
            return
        except Exception as e:
            logger.warning("Scheduler error: %s", e)

        try:
            await asyncio.sleep(settings.scheduler_interval)
        except asyncio.CancelledError:
            logger.info("Scheduler shutting down during sleep")
            return
