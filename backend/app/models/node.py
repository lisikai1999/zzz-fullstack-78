from pydantic import BaseModel, Field
from typing import Optional


class Taint(BaseModel):
    key: str
    value: str = ""
    effect: str = "NoSchedule"  # NoSchedule | PreferNoSchedule | NoExecute


class NodeCreate(BaseModel):
    name: str
    cpu_capacity: int = Field(description="Millicores, e.g. 4000 = 4 cores")
    memory_capacity: int = Field(description="Megabytes")
    labels: dict[str, str] = Field(default_factory=dict)
    taints: list[Taint] = Field(default_factory=list)
    is_simulated: bool = True


class NodeUpdate(BaseModel):
    labels: Optional[dict[str, str]] = None
    taints: Optional[list[Taint]] = None
    status: Optional[str] = None


class NodeResponse(BaseModel):
    id: str
    name: str
    cpu_capacity: int
    memory_capacity: int
    cpu_allocated: int
    memory_allocated: int
    labels: dict[str, str]
    taints: list[Taint]
    status: str
    is_simulated: bool
    created_at: str
    updated_at: str
