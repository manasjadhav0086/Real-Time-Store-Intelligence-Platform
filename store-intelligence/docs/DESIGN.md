# Store Intelligence Platform — Design Document

## Architecture

```text
CCTV Videos (data/videos/)
    ↓
YOLOv8n Detection (pipeline/detect.py)
    ↓
ByteTrack Tracking (pipeline/track.py)
    ↓
Entry/Exit Line Crossing (pipeline/session_manager.py)
    ↓
Reentry Detection (pipeline/reentry_detector.py)
    ↓
Staff Exclusion (pipeline/staff_detector.py)
    ↓
Zone Mapping — Brigade Road layout (pipeline/zones.py + data/zones.json)
    ↓
Dwell + Queue Detection (pipeline/run_pipeline.py)
    ↓
Event Generator → data/events.jsonl (pipeline/event_generator.py)
    ↓
POST /events/ingest → SQLite (app/ingestion.py)
    ↓
Metrics / Funnel / Heatmap / Anomalies (app/)
    ↓
Streamlit Dashboard (dashboard/app.py)
```

## Store Configuration — Brigade Road

| Store ID | Name | Cameras |
|----------|------|---------|
| STORE_BLR_001 | Brigade Road | CAM_ENTRY_01, CAM_FLOOR_01, CAM_BILLING_01 |

### Zones (mapped from store layout)

| Zone | Layout Area | Brands |
|------|-------------|--------|
| ENTRANCE | Left glass door | — |
| SKINCARE | Top wall (green bays) | EB, TFS, GV, DermDoc, Minimalist, Aqualogica, Pilgrim, D&K |
| MAKEUP | Bottom wall (orange bays) | Maybelline, Faces, Lakme, Swiss+Renee, Mars+Nybae |
| HAIRCARE | Bottom-right | Lo'real, Streax |
| BILLING | Cash counter (right) | — |

Zone polygons use normalized coordinates (0–1) so they work across camera resolutions.

## Data Flow

1. **Capture**: CCTV feeds from 3 camera types per store
2. **Process**: `python -m pipeline.run_pipeline data/videos/footage.mp4`
3. **Persist**: Events written to JSONL and ingested via API
4. **Correlate**: POS transactions matched to billing zone visits (5-min window)
5. **Analyze**: Metrics, funnel, heatmap, anomalies computed on demand
6. **Visualize**: Streamlit dashboard polls API every 5 seconds

## Event Lifecycle

```
ENTRY → ZONE_ENTER → ZONE_DWELL (every 30s) → BILLING_QUEUE_JOIN → EXIT
                  ↘ REENTRY (if return within 15 min)
                  ↘ STAFF_FLAG (if rule-based staff detection triggers)
```

### Event Schema

Every event conforms to:

```json
{
  "event_id": "uuid",
  "store_id": "STORE_BLR_001",
  "camera_id": "CAM_FLOOR_01",
  "visitor_id": "VIS_001",
  "event_type": "ZONE_ENTER",
  "timestamp": "ISO-8601",
  "zone_id": "SKINCARE",
  "dwell_ms": 0,
  "is_staff": false,
  "confidence": 0.95,
  "metadata": {}
}
```

## Database Schema

- **events** — all raw events with dedup on `event_id`
- **sessions** — visitor sessions (entry/exit/purchase_flag)
- **transactions** — POS data for conversion correlation

## AI-Assisted Decisions

| Decision | Rationale |
|----------|-----------|
| Normalized zone polygons | Brigade Road layout is visual; normalized coords allow reuse across camera FOVs without re-calibration per resolution |
| Appearance-based reentry | Color histogram cosine similarity is lightweight vs. full ReID models; sufficient for 15-min window |
| Rule-based staff detection | No labeled staff dataset available; frequency + zone coverage + duration is interpretable and tunable |
| SQLite | Zero-config deployment; sufficient for single-store pilot at Brigade Road |
| JSONL + API dual write | Pipeline writes locally for audit; API ingestion enables live feeds and deduplication |

## API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/events/ingest` | Idempotent event ingestion |
| GET | `/stores/{id}/metrics` | Visitors, conversion, dwell, queue, abandonment |
| GET | `/stores/{id}/funnel` | Entry → Zone → Billing → Purchase |
| GET | `/stores/{id}/heatmap` | Zone intensity 0–100 |
| GET | `/stores/{id}/anomalies` | Queue spike, conversion drop, dead zone |
| GET | `/health` | Feed freshness check |

## Logging

Every API request emits structured JSON:

```json
{"trace_id": "uuid", "endpoint": "/stores/STORE_BLR_001/metrics", "latency_ms": 12.5, "status_code": 200}
```
