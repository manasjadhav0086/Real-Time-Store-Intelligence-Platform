from pathlib import Path

from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


class Settings(BaseSettings):
    base_dir: str = str(BASE_DIR)
    events_jsonl_path: str = str(DATA_DIR / "events.jsonl")
    sample_events_path: str = str(DATA_DIR / "sample_events.jsonl")
    pos_csv_path: str = str(DATA_DIR / "pos_transactions.csv")
    pos_sample_path: str = str(DATA_DIR / "pos_sample.csv")
    cameras_path: str = str(DATA_DIR / "cameras.json")
    zones_path: str = str(DATA_DIR / "zones.json")
    clips_dir: str = str(BASE_DIR.parent / "clips")
    data_provided_dir: str = str(BASE_DIR.parent / "data-provided")
    store_manifest_path: str = str(DATA_DIR / "store_manifest.json")
    reentry_window_minutes: int = 15
    face_match_threshold: float = 0.52
    body_match_threshold: float = 0.72
    profile_retention_days: int = 30
    face_models_dir: str = str(BASE_DIR / "models")
    dwell_emit_interval_ms: int = 30_000
    pos_correlation_window_minutes: int = 5
    stale_feed_threshold_seconds: int = 300
    # Streaming / inference (tune for CPU: higher detect_every_n = faster, choppier boxes)
    stream_target_fps: int = 20
    stream_display_fps: int = 25
    stream_detect_every_n: int = 2
    stream_inference_width: int = 640
    stream_jpeg_quality: int = 68
    stream_live_track_interval_ms: int = 750
    yolo_imgsz: int = 416
    yolo_min_confidence: float = 0.2
    # Dashboard analytics cache (seconds)
    dashboard_cache_ttl_seconds: int = 5
    default_store_id: str = "ST1008"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    dashboard_api_url: str = "http://localhost:8000"
    supabase_url: str = ""
    supabase_key: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    class Config:
        env_prefix = "SI_"
        env_file = ".env"
        extra = "ignore"


settings = Settings()
