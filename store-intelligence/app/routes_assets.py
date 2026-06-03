"""Store assets: manifest, layout floor plan, clip inventory."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.store_manifest import (
    cameras_for_api,
    clips_dir,
    data_provided_path,
    layout_path,
    list_clips,
    load_manifest,
    provider_zones,
)

router = APIRouter(tags=["assets"])


@router.get("/assets/manifest")
def get_manifest():
    m = load_manifest()
    clips = list_clips()
    events_path = data_provided_path("events_jsonl")
    pos_path = data_provided_path("pos_csv")
    layout = layout_path("primary")
    return {
        **m,
        "clips_inventory": clips,
        "data_files": {
            "events_jsonl": {
                "path": str(events_path) if events_path else None,
                "exists": events_path is not None,
            },
            "pos_csv": {
                "path": str(pos_path) if pos_path else None,
                "exists": pos_path is not None,
            },
        },
        "layout_file": layout.name if layout else None,
        "cameras_resolved": cameras_for_api(),
    }


@router.get("/assets/zones")
def get_zones():
    m = load_manifest()
    return {
        "provider_zones": provider_zones(),
        "brigade_zones": m.get("brigade_zones") or {},
    }


@router.get("/assets/layout")
def get_layout_image():
    path = layout_path("primary") or layout_path("alternate")
    if not path:
        raise HTTPException(404, "Store layout PNG not found in clips/")
    return FileResponse(path, media_type="image/png", filename=path.name)


@router.get("/assets/clips")
def get_clips():
    return list_clips()
