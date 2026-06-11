from pydantic import BaseModel, Field
from typing import Optional


class HPACreate(BaseModel):
    name: str
    namespace: str = "default"
    target_replica_set_id: str
    min_replicas: int = 1
    max_replicas: int
    target_cpu_utilization: int = Field(description="Percentage, e.g. 50")
    cooldown_seconds: int = 60


class HPAUpdate(BaseModel):
    min_replicas: Optional[int] = None
    max_replicas: Optional[int] = None
    target_cpu_utilization: Optional[int] = None
    cooldown_seconds: Optional[int] = None


class HPAResponse(BaseModel):
    id: str
    name: str
    namespace: str
    target_replica_set_id: str
    min_replicas: int
    max_replicas: int
    target_cpu_utilization: int
    current_replicas: Optional[int]
    desired_replicas: Optional[int]
    last_scale_time: Optional[str]
    cooldown_seconds: int
    created_at: str
    updated_at: str
