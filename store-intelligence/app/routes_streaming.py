"""WebSocket and streaming API routes."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from app.config import settings

MJPEG_FRAME_INTERVAL = 1.0 / max(settings.stream_display_fps, 1)
from app.store_manifest import clips_dir, cameras_for_api
from app.streaming import StreamManager, CAMERA_MAP
from pipeline.shelf_categories import load_shelf_zones

router = APIRouter(tags=["streaming"])


def _manager() -> StreamManager:
    return StreamManager.get(clips_dir())


@router.get("/streams")
def list_streams():
    api_cams = cameras_for_api()
    if api_cams:
        return [
            {
                **cam,
                "store_id": settings.default_store_id,
                "stream_url": f"/streams/{cam['camera_id']}/mjpeg",
                "ws_url": "/ws/events",
            }
            for cam in api_cams
            if cam.get("clip_available")
        ]
    return [
        {
            "camera_id": cam_id,
            "store_id": cfg.store_id,
            "camera_type": cfg.camera_type,
            "zones": cfg.zones,
            "label": cam_id,
            "clip_available": True,
            "stream_url": f"/streams/{cam_id}/mjpeg",
            "ws_url": "/ws/events",
        }
        for cam_id, cfg in CAMERA_MAP.items()
    ]


@router.post("/streams/start")
def start_streams(camera_id: Optional[str] = None):
    mgr = _manager()
    if camera_id:
        mgr.start_camera(camera_id)
    else:
        mgr.start_all()
    return {"status": "started", "camera_id": camera_id or "all"}


@router.get("/streams/stats")
def stream_stats():
    mgr = _manager()
    return mgr.aggregate_stats()


@router.get("/streams/{camera_id}/mjpeg")
async def mjpeg_stream(camera_id: str):
    mgr = _manager()
    proc = mgr.get_processor(camera_id)
    proc.start()

    async def generate():
        while True:
            jpeg = proc.get_frame_jpeg()
            if jpeg:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                )
            await asyncio.sleep(MJPEG_FRAME_INTERVAL)

    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.get("/shelf-zones")
def shelf_zones():
    from app.store_manifest import provider_zones

    zones = provider_zones()
    if zones:
        return [
            {
                "zone_id": z["zone_id"],
                "label": z["label"],
                "category": (z.get("zone_type") or "zone").lower(),
                "color": z.get("color", "#662d91"),
                "brands": [],
            }
            for z in zones
        ]
    return load_shelf_zones(settings.zones_path, settings.default_store_id)


@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    await websocket.accept()
    mgr = _manager()
    queue: asyncio.Queue = asyncio.Queue()

    def on_event(event: dict):
        try:
            queue.put_nowait(event)
        except Exception:
            pass

    mgr.subscribe(on_event)

    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=1.0)
                await websocket.send_json(event)
            except asyncio.TimeoutError:
                stats = mgr.aggregate_stats()
                await websocket.send_json({"type": "stats", "data": stats})
    except WebSocketDisconnect:
        mgr.event_subscribers.remove(on_event)
