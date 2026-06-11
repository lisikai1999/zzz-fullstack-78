from pydantic import BaseModel, Field
from typing import Optional


class ReplicaSetCreate(BaseModel):
    name: str
    namespace: str = "default"
    replicas: int
    pod_template: dict  # PodCreate fields minus name
    labels: dict[str, str] = Field(default_factory=dict)


class ReplicaSetUpdate(BaseModel):
    replicas: Optional[int] = None


class ReplicaSetResponse(BaseModel):
    id: str
    name: str
    namespace: str
    replicas: int
    pod_template: dict
    labels: dict[str, str]
    created_at: str
    updated_at: str
