"""FastAPI application entry point."""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.routes_streaming import router as streaming_router
from app.routes_live import router as live_router
from app.routes_dashboard import router as dashboard_router
from app.routes_assets import router as assets_router

from app.anomalies import detect_anomalies
from app.config import settings
from app.funnel import compute_funnel
from app.health import get_health
from app.heatmap import compute_heatmap
from app.ingestion import ingest_events
from app.logging_middleware import RequestLoggingMiddleware
from app.metrics import correlate_pos, compute_metrics
from app.pos_summary import compute_pos_summary
from app.seed import load_seed_data_if_empty
from app.schemas import (
    AnomaliesResponse,
    FunnelResponse,
    HealthResponse,
    HeatmapResponse,
    IngestRequest,
    IngestResult,
    MetricsResponse,
)

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_seed_data_if_empty()
    yield


app = FastAPI(
    title="Store Intelligence Platform",
    description="CCTV-to-analytics retail intelligence API (Supabase)",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(streaming_router)
app.include_router(live_router)
app.include_router(dashboard_router)
app.include_router(assets_router)


@app.post("/events/ingest", response_model=IngestResult)
def ingest(payload: IngestRequest) -> IngestResult:
    if not payload.events:
        raise HTTPException(status_code=400, detail="No events provided")
    result = ingest_events(payload.events)
    correlate_pos(payload.events[0].store_id)
    return result


@app.get("/stores/{store_id}/metrics", response_model=MetricsResponse)
def store_metrics(store_id: str) -> MetricsResponse:
    return compute_metrics(store_id)


@app.get("/stores/{store_id}/funnel", response_model=FunnelResponse)
def store_funnel(store_id: str) -> FunnelResponse:
    return compute_funnel(store_id)


@app.get("/stores/{store_id}/pos/summary")
def store_pos_summary(store_id: str):
    return compute_pos_summary(store_id)


@app.get("/stores/{store_id}/heatmap", response_model=HeatmapResponse)
def store_heatmap(store_id: str) -> HeatmapResponse:
    return compute_heatmap(store_id)


@app.get("/stores/{store_id}/anomalies", response_model=AnomaliesResponse)
def store_anomalies(store_id: str) -> AnomaliesResponse:
    return detect_anomalies(store_id)


@app.get("/stores/{store_id}/behavior")
def store_behavior(store_id: str):
    from app.behavior_analytics import compute_behavior_analytics

    return compute_behavior_analytics(store_id)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return get_health()


@app.get("/stores/{store_id}/cameras")
def store_cameras(store_id: str):
    from app.store_manifest import cameras_for_api

    return cameras_for_api()
