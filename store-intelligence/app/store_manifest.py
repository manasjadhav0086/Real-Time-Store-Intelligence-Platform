"""Load store asset manifest (clips, layouts, data-provided paths)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import settings

MANIFEST_PATH = Path(settings.base_dir) / "data" / "store_manifest.json"


@lru_cache
def load_manifest() -> dict[str, Any]:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text())
    return {}


def clips_dir() -> Path:
    m = load_manifest()
    raw = m.get("clips_dir") or settings.clips_dir
    p = Path(raw)
    if not p.is_absolute():
        p = Path(settings.base_dir) / p
    return p.resolve()


def resolve_clip_path(camera: dict) -> Path | None:
    """Return first existing clip file for a camera entry."""
    root = clips_dir()
    for name in [camera.get("clip", "")] + list(camera.get("fallback_clips") or []):
        if not name:
            continue
        path = root / name
        if path.exists():
            return path
    return None


def layout_path(which: str = "primary") -> Path | None:
    m = load_manifest()
    layout = m.get("layout") or {}
    key = which if which in layout else "primary"
    name = layout.get(key)
    if not name:
        return None
    p = clips_dir() / name
    return p if p.exists() else None


def data_provided_path(kind: str) -> Path | None:
    """kind: events_jsonl | pos_csv"""
    m = load_manifest()
    rel = (m.get("data_sources") or {}).get(kind)
    if not rel:
        return None
    p = Path(rel)
    if not p.is_absolute():
        p = Path(settings.base_dir) / p
    return p.resolve() if p.exists() else None


def list_clips() -> list[dict[str, Any]]:
    root = clips_dir()
    if not root.exists():
        return []
    videos = sorted(root.glob("*.mp4"))
    layouts = sorted(root.glob("*.png"))
    return {
        "clips_dir": str(root),
        "videos": [{"name": v.name, "size_mb": round(v.stat().st_size / 1e6, 1)} for v in videos],
        "layouts": [{"name": l.name} for l in layouts],
    }


def cameras_for_api() -> list[dict[str, Any]]:
    m = load_manifest()
    out = []
    for cam in m.get("cameras") or []:
        clip = resolve_clip_path(cam)
        out.append(
            {
                "camera_id": cam["camera_id"],
                "camera_type": cam["type"],
                "label": cam.get("label", cam["camera_id"]),
                "zones": cam.get("zones", []),
                "clip": cam.get("clip"),
                "clip_file": clip.name if clip else None,
                "clip_available": clip is not None,
                "clip_path": str(clip) if clip else None,
                "entry_primary": bool(cam.get("entry_primary")),
            }
        )
    return out


def provider_zones() -> list[dict[str, Any]]:
    return list(load_manifest().get("provider_zones") or [])
