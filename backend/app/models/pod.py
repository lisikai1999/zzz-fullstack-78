from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class PodPhase(str, Enum):
    PENDING = "Pending"
    SCHEDULED = "Scheduled"
    RUNNING = "Running"
    FAILED = "Failed"
    SUCCEEDED = "Succeeded"
    TERMINATING = "Terminating"


class Toleration(BaseModel):
    key: str
    operator: str = "Equal"  # Equal | Exists
    value: str = ""
    effect: str = ""  # empty matches all effects


class AffinityTerm(BaseModel):
    label_key: str
    label_value: str
    topology_key: str = "node"


class PodAffinity(BaseModel):
    pod_affinity: list[AffinityTerm] = Field(default_factory=list)
    pod_anti_affinity: list[AffinityTerm] = Field(default_factory=list)


class HealthCheck(BaseModel):
    type: str = "http"  # http | tcp
    path: str = "/health"
    port: int = 8080
    initial_delay_seconds: int = 5
    period_seconds: int = 10
    failure_threshold: int = 3


class PodCreate(BaseModel):
    name: str
    namespace: str = "default"
    image: str
    command: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    cpu_request: int = Field(description="Millicores")
    memory_request: int = Field(description="MB")
    node_selector: dict[str, str] = Field(default_factory=dict)
    tolerations: list[Toleration] = Field(default_factory=list)
    affinity: Optional[PodAffinity] = None
    health_check: Optional[HealthCheck] = None
    labels: dict[str, str] = Field(default_factory=dict)
    replica_set_id: Optional[str] = None


class PodResponse(BaseModel):
    id: str
    name: str
    namespace: str
    image: str
    command: list[str]
    env: dict[str, str]
    cpu_request: int
    memory_request: int
    node_selector: dict[str, str]
    tolerations: list[Toleration]
    affinity: Optional[PodAffinity]
    node_id: Optional[str]
    phase: str
    container_id: Optional[str]
    restart_count: int
    replica_set_id: Optional[str]
    health_check: Optional[HealthCheck]
    is_ready: bool
    labels: dict[str, str]
    last_scheduled_at: Optional[str]
    created_at: str
    updated_at: str
