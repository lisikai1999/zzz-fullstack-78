from pydantic import BaseModel, Field
from typing import Optional


class Endpoint(BaseModel):
    pod_id: str
    ip: str
    port: int


class ServiceCreate(BaseModel):
    name: str
    namespace: str = "default"
    selector: dict[str, str]
    port: int
    target_port: int


class ServiceResponse(BaseModel):
    id: str
    name: str
    namespace: str
    selector: dict[str, str]
    port: int
    target_port: int
    endpoints: list[Endpoint]
    created_at: str
    updated_at: str
