"""Pydantic request/response schemas."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class EventIn(BaseModel):
    event_id: str
    store_id: str
    camera_id: Optional[str] = None
    visitor_id: Optional[str] = None
    event_type: str
    timestamp: datetime
    zone_id: Optional[str] = None
    dwell_ms: int = 0
    is_staff: bool = False
    confidence: float = Field(ge=0.0, le=1.0, default=0.95)
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestRequest(BaseModel):
    events: list[EventIn]


class IngestResult(BaseModel):
    accepted: int
    duplicates: int
    errors: list[dict[str, Any]]


class MetricsResponse(BaseModel):
    unique_visitors: int
    conversion_rate: float
    avg_dwell_time: float
    queue_depth: int
    abandonment_rate: float


class FunnelResponse(BaseModel):
    entry: int
    zone_visit: int
    billing: int
    purchase: int


class HeatmapResponse(BaseModel):
    zones: dict[str, float]


class AnomalyItem(BaseModel):
    severity: str
    type: str
    message: str
    suggested_action: str
    value: Optional[float] = None


class AnomaliesResponse(BaseModel):
    store_id: str
    anomalies: list[AnomalyItem]


class HealthResponse(BaseModel):
    status: str
    last_event_timestamp: Optional[str] = None
    stale_feed: bool = False


class RequestLog(BaseModel):
    trace_id: str
    endpoint: str
    latency_ms: float
    status_code: int
