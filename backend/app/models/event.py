from pydantic import BaseModel, Field
from typing import Optional


class EventResponse(BaseModel):
    id: int
    timestamp: str
    type: str
    reason: str
    object_kind: Optional[str]
    object_id: Optional[str]
    message: Optional[str]
    details: dict


class SchedulingDecisionResponse(BaseModel):
    id: int
    pod_id: str
    timestamp: str
    filter_results: list[dict]
    score_results: list[dict]
    selected_node_id: Optional[str]
    outcome: str
