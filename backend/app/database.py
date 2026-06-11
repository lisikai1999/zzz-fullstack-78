import aiosqlite
from contextlib import asynccontextmanager

from app.config import settings

DDL = """
CREATE TABLE IF NOT EXISTS nodes (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    cpu_capacity INTEGER NOT NULL,
    memory_capacity INTEGER NOT NULL,
    cpu_allocated INTEGER DEFAULT 0,
    memory_allocated INTEGER DEFAULT 0,
    labels TEXT DEFAULT '{}',
    taints TEXT DEFAULT '[]',
    status TEXT DEFAULT 'Ready',
    is_simulated INTEGER DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pods (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    namespace TEXT DEFAULT 'default',
    image TEXT NOT NULL,
    command TEXT DEFAULT '[]',
    env TEXT DEFAULT '{}',
    cpu_request INTEGER NOT NULL,
    memory_request INTEGER NOT NULL,
    node_selector TEXT DEFAULT '{}',
    tolerations TEXT DEFAULT '[]',
    affinity TEXT DEFAULT '{}',
    node_id TEXT,
    phase TEXT DEFAULT 'Pending',
    container_id TEXT,
    restart_count INTEGER DEFAULT 0,
    replica_set_id TEXT,
    health_check TEXT,
    is_ready INTEGER DEFAULT 0,
    health_check_failures INTEGER DEFAULT 0,
    labels TEXT DEFAULT '{}',
    last_scheduled_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (node_id) REFERENCES nodes(id),
    FOREIGN KEY (replica_set_id) REFERENCES replica_sets(id)
);

CREATE TABLE IF NOT EXISTS replica_sets (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    namespace TEXT DEFAULT 'default',
    replicas INTEGER NOT NULL,
    pod_template TEXT NOT NULL,
    labels TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS services (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    namespace TEXT DEFAULT 'default',
    selector TEXT NOT NULL,
    port INTEGER NOT NULL,
    target_port INTEGER NOT NULL,
    endpoints TEXT DEFAULT '[]',
    rr_index INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hpa (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    namespace TEXT DEFAULT 'default',
    target_replica_set_id TEXT NOT NULL,
    min_replicas INTEGER DEFAULT 1,
    max_replicas INTEGER NOT NULL,
    target_cpu_utilization INTEGER NOT NULL,
    current_replicas INTEGER,
    desired_replicas INTEGER,
    last_scale_time TEXT,
    cooldown_seconds INTEGER DEFAULT 60,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (target_replica_set_id) REFERENCES replica_sets(id)
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    type TEXT NOT NULL,
    reason TEXT NOT NULL,
    object_kind TEXT,
    object_id TEXT,
    message TEXT,
    details TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS scheduling_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pod_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    filter_results TEXT DEFAULT '[]',
    score_results TEXT DEFAULT '[]',
    selected_node_id TEXT,
    outcome TEXT NOT NULL,
    FOREIGN KEY (pod_id) REFERENCES pods(id)
);
"""


async def init_db():
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.executescript(DDL)
        await db.commit()


@asynccontextmanager
async def get_db():
    db = await aiosqlite.connect(settings.db_path)
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()
