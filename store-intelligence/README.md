# Store Intelligence Platform

Real-time retail analytics for **Purplle — Brigade Road (ST1008)**.  
CCTV clips → YOLO detection → visitor/staff classification → face recognition → Supabase → React live dashboard.

---

## Table of contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Camera mapping](#camera-mapping)
- [Detection logic](#detection-logic)
- [Project structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [API reference](#api-reference)
- [Dashboard](#dashboard)
- [Event types](#event-types)
- [Data sources](#data-sources)
- [Testing](#testing)
- [Docker](#docker)
- [Troubleshooting](#troubleshooting)
- [Privacy & compliance](#privacy--compliance)
- [Documentation](#documentation)

---

## Overview

This platform ingests CCTV footage from five store cameras, runs computer-vision pipelines to detect and track people, and produces structured retail events (entry, exit, zone visits, billing queue, returning customers). Events are persisted to **Supabase** and surfaced on a **React dashboard** with live MJPEG video overlays.

**Store:** Brigade Road, Bangalore  
**Store ID:** `ST1008`  
**Footage:** ~2.3 min clips per camera (10 April 2026, ~20:10 on-screen time)

---

## Features

### Live video & detection
- **5 simultaneous camera streams** with YOLOv8n + ByteTrack overlays
- **STAFF / VISITOR / OUTSIDE** labels on every bounding box
- **Inside/outside gate** on entry camera — pedestrians outside the glass door are not counted as staff or visitors
- MJPEG streaming at `/streams/{camera_id}/mjpeg`

### People analytics
| Capability | Description |
|------------|-------------|
| **Staff vs visitor** | Black-uniform detection + CAM_4 back-office; deduplicated store-wide |
| **Solo vs group** | Group classification at entry (CAM_3) |
| **Entry / exit** | Line-crossing on entry camera; visitor sessions |
| **Returning customers** | Face (YuNet + SFace) + body signature matching across visits |
| **Re-entry** | Short-term same-day re-entry within 15 min window |
| **Shelf zones** | Skincare, Makeup, Haircare, Billing, Back Office heatmap |
| **Customer flow** | Entry → Browse → Billing → Purchase → Exit funnel |
| **Billing queue** | Queue depth + wait estimate on CAM_5 |
| **Entry-to-purchase time** | Per-session timing when POS is correlated |

### Backend & data
- **FastAPI** REST + WebSocket (`/ws/events`)
- **Supabase** PostgreSQL + Realtime (events, sessions, profiles, queue)
- **Supabase PostgreSQL** for all events, sessions, transactions, and analytics
- POS transaction ingestion and correlation

---

## Architecture

```text
┌─────────────────────────────────────────────────────────────────┐
│  CCTV Clips (../clips/CAM 1–5.mp4)                              │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│  LiveStreamProcessor (app/streaming.py)                         │
│  ├─ YOLOv8n person detection                                    │
│  ├─ ByteTrack multi-object tracking                             │
│  ├─ Inside/outside gate (entry line)                            │
│  ├─ UniformStaffDetector → STAFF                                │
│  ├─ VisitorIdentityService → face + body returning match        │
│  ├─ GroupDetector → solo / group                                │
│  ├─ EntryExitDetector → ENTRY / EXIT                            │
│  ├─ ZoneMapper → shelf zone events                              │
│  └─ StaffRegistry → unique staff count (cross-camera dedup)     │
└───────────────┬─────────────────────────────┬───────────────────┘
                │                             │
                ▼                             ▼
┌───────────────────────────┐   ┌───────────────────────────────┐
│  Supabase                 │   │  WebSocket + MJPEG            │
│  events, sessions,        │   │  /ws/events, /streams/*/mjpeg │
│  visitor_profiles, queue  │   └───────────────┬───────────────┘
└───────────────┬───────────┘                   │
                │                                 ▼
                │               ┌─────────────────────────────────┐
                └──────────────►│  React Dashboard (web/)         │
                                │  Live feeds, KPIs, funnel,      │
                                │  returning customers, sessions  │
                                └─────────────────────────────────┘
```

**Offline pipeline** (`pipeline/run_pipeline.py`) processes single videos to JSONL events for batch ingestion via `POST /events/ingest`.

---

## Camera mapping

| Camera | Clip file | Role | Analytics |
|--------|-----------|------|-----------|
| **CAM_3** | `CAM 3.mp4` | Entry | Entry/exit line, solo/group, returning customer ID |
| **CAM_1** | `CAM 1.mp4` | Floor — Skincare | Zone dwell, shelf heatmap |
| **CAM_2** | `CAM 2.mp4` | Floor — Makeup / Haircare | Zone dwell, shelf heatmap |
| **CAM_5** | `CAM 5.mp4` | Billing | Queue depth, conversion proxy |
| **CAM_4** | `CAM 4.mp4` | Staff / back office | Staff presence |

Clips live at `../clips/` relative to this project (configurable via `SI_CLIPS_DIR`).

---

## Detection logic

### Inside vs outside (entry camera)
On **CAM_3**, a horizontal **entry line** divides the frame:
- **Above the line** → `OUTSIDE` (gray label, excluded from staff/visitor counts)
- **Below the line** → `INSIDE` (staff/visitor classification applies)

Tune the line in `app/streaming.py` → `CAMERA_MAP["CAM_3"].entry_line_y` (default `0.55`).

### Staff
1. Person must be **inside the store** (see above)
2. **CAM_4:** always staff when in back-office zone
3. **Other cameras:** dark torso ratio ≥ 55% (black uniform heuristic)
4. **StaffRegistry** deduplicates the same staff member across cameras and track-ID churn

### Visitors
- Classified at entry after crossing the inside line
- Labels: `VISITOR` + `SOLO` / `GROUP` / `RETURNING` + visitor ID + zone
- Returning customers matched via face embedding (OpenCV SFace) or body HSV histogram

### Face recognition models
Auto-downloaded to `models/` on first run:
- `face_detection_yunet_2023mar.onnx`
- `face_recognition_sface_2021dec.onnx`

Manual download:
```bash
python3 -c "from pipeline.face_recognizer import ensure_models; ensure_models()"
```

---

## Project structure

```text
store-intelligence/
├── app/                    # FastAPI backend
│   ├── main.py             # REST routes, lifespan
│   ├── streaming.py        # Live video processors + StreamManager
│   ├── routes_streaming.py # MJPEG, WebSocket, /streams/*
│   ├── routes_live.py      # Supabase proxy for React
│   ├── supabase_client.py  # Event/session/profile sync
│   ├── metrics.py          # Business metrics
│   ├── funnel.py           # Conversion funnel
│   └── ...
├── pipeline/               # Computer vision
│   ├── detect.py           # YOLOv8n
│   ├── track.py            # ByteTrack
│   ├── face_recognizer.py  # YuNet + SFace
│   ├── visitor_identity.py # Returning customer matching
│   ├── staff_registry.py   # Unique staff counting
│   ├── uniform_staff.py    # Black uniform detection
│   ├── group_detector.py   # Solo vs group
│   ├── session_manager.py  # Entry/exit + sessions
│   └── run_pipeline.py     # Offline batch pipeline
├── web/                    # React + Vite dashboard
│   └── src/
│       ├── App.tsx
│       ├── components/     # CameraGrid, LiveEvents, etc.
│       └── hooks/useLiveData.ts
├── supabase/
│   ├── schema.sql          # Full database schema
│   └── migration_face_recognition.sql
├── data/                   # zones.json, cameras.json, sample events
├── models/                 # Face ONNX models (gitignored)
├── tests/
├── dashboard/              # Legacy Streamlit dashboard
├── docs/                   # DESIGN.md, CHOICES.md
├── docker-compose.yml
└── requirements.txt
```

---

## Prerequisites

- **Python 3.9+** (3.10+ recommended)
- **Node.js 18+** and npm
- **CCTV clips** in `../clips/` (CAM 1–5.mp4)
- **Supabase project** (optional but required for live persistence)
- ~2 GB disk for Python deps + YOLO weights + face models

---

## Quick start

### 1. Supabase setup

1. Create a project at [supabase.com](https://supabase.com)
2. Run `supabase/schema.sql` in the **SQL Editor**
3. If upgrading an existing DB, also run:
   - `supabase/migration_face_recognition.sql`
   - `supabase/migration_transactions_metadata.sql`

### 2. Environment files

```bash
cd store-intelligence
cp .env.example .env
cp web/.env.example web/.env
```

Edit `.env` (backend — use **service role** key, never commit):
```env
SI_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SI_SUPABASE_KEY=your-service-role-key
SI_CLIPS_DIR=../clips
SI_DEFAULT_STORE_ID=ST1008
```

Edit `web/.env` (frontend — **leave API URL empty in dev** to use Vite proxy):
```env
VITE_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
VITE_API_URL=
VITE_WS_URL=
```

> **Why empty `VITE_API_URL`?** On macOS, `localhost:8000` may hit Supabase Kong (Docker) instead of FastAPI. The Vite dev server proxies API calls to `127.0.0.1:8000`.

### 3. Backend

```bash
cd store-intelligence

# Recommended: virtualenv
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

# Start API (use python3 -m if uvicorn not on PATH)
python3 -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

First run downloads **YOLOv8n** weights automatically.

### 4. React dashboard

```bash
cd web
npm install
npm run dev
```

Open **http://localhost:5173**

### 5. Start live streams

The dashboard auto-calls `POST /streams/start` on load. Or manually:

```bash
curl -X POST http://127.0.0.1:8000/streams/start
```

---

## Configuration

All backend settings use the `SI_` prefix in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `SI_SUPABASE_URL` | — | Supabase project URL |
| `SI_SUPABASE_KEY` | — | Service role key (backend only) |
| `SI_CLIPS_DIR` | `../clips` | Path to CCTV MP4 files |
| `SI_DEFAULT_STORE_ID` | `ST1008` | Store identifier |
| `SI_REENTRY_WINDOW_MINUTES` | `15` | Short-term re-entry window |
| `SI_PROFILE_RETENTION_DAYS` | `30` | Visitor profile retention |
| `SI_FACE_MATCH_THRESHOLD` | `0.52` | Face similarity threshold |
| `SI_BODY_MATCH_THRESHOLD` | `0.72` | Body signature threshold |
| `SI_CORS_ORIGINS` | `http://localhost:5173,...` | Allowed CORS origins |

Zone polygons: `data/zones.json`  
Camera config: `data/cameras.json`

---

## API reference

Interactive docs: **http://127.0.0.1:8000/docs**

### Streaming & live

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/streams` | List cameras and stream URLs |
| `POST` | `/streams/start` | Start all (or one) live processors |
| `GET` | `/streams/stats` | Aggregated live KPIs |
| `GET` | `/streams/{camera_id}/mjpeg` | Annotated MJPEG stream |
| `WS` | `/ws/events` | Real-time events + stats push |
| `GET` | `/shelf-zones` | Shelf zone definitions |
| `GET` | `/live/events` | Recent events (Supabase proxy) |
| `GET` | `/live/sessions` | Visitor sessions |
| `GET` | `/live/queue` | Queue snapshots |
| `GET` | `/live/returning-customers` | Returning visitor profiles |
| `GET` | `/live/status` | Supabase connectivity check |
| `GET` | `/live/dashboard` | Aggregated KPIs, funnel, POS, Supabase table counts |

### Analytics (Supabase)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/events/ingest` | Batch ingest events |
| `GET` | `/stores/{store_id}/metrics` | Footfall, conversion, dwell |
| `GET` | `/stores/{store_id}/funnel` | Entry → purchase funnel |
| `GET` | `/stores/{store_id}/heatmap` | Zone activity heatmap |
| `GET` | `/stores/{store_id}/anomalies` | Detected anomalies |
| `GET` | `/stores/{store_id}/cameras` | Camera metadata |
| `GET` | `/health` | API health + feed staleness |

---

## Dashboard

The React app at `web/` is a **Purplle-branded operations dashboard** with sidebar navigation:

| Section | Content |
|---------|---------|
| **Overview** | KPIs, Supabase table counts, quick funnel |
| **Live cameras** | 5 MJPEG feeds with YOLO overlays |
| **Analytics** | Conversion funnel, billing queue, shelf heatmap |
| **POS & revenue** | Orders, revenue, top brands, hourly chart |
| **Customers** | Returning profiles + visitor sessions (Supabase Realtime) |
| **Data & events** | Live event stream (`events` table) |

**Status bar:** WebSocket (FastAPI), Supabase connection, Realtime channel.

**API:** `GET /live/dashboard` aggregates Supabase analytics, POS summary, stream stats, and table counts.

### Video overlay legend

| Label | Color | Meaning |
|-------|-------|---------|
| `OUTSIDE` | Gray | Person outside store (entry cam only) |
| `STAFF` | Purple | Store staff (inside only) |
| `VISITOR · SOLO` | Green | New/solo customer |
| `VISITOR · GROUP` | Orange | Group visit |
| `VISITOR · RETURNING` | Gold | Recognized returning customer |

---

## Event types

| Type | Description |
|------|-------------|
| `ENTRY` | Visitor entered store |
| `EXIT` | Visitor left store |
| `RETURNING_CUSTOMER` | Recognized repeat visitor (face/body match) |
| `REENTRY` | Same visitor re-entered within re-entry window |
| `ZONE_ENTER` | Visitor entered a shelf zone |
| `ZONE_DWELL` | Extended dwell in zone |
| `BILLING_QUEUE_JOIN` | Queue depth update |
| `STAFF_FLAG` | Staff identified (offline pipeline) |

Event schema (Supabase `events` table):
```json
{
  "event_id": "uuid",
  "store_id": "ST1008",
  "camera_id": "CAM_3",
  "visitor_id": "VIS_001",
  "event_type": "ENTRY",
  "timestamp": "2026-04-10T14:40:00Z",
  "zone_id": "ENTRANCE",
  "shelf_category": "entry",
  "is_staff": false,
  "visit_type": "solo",
  "group_size": 1,
  "queue_depth": null,
  "confidence": 0.92,
  "metadata": {}
}
```

---

## Data sources

| Source | Location | Use |
|--------|----------|-----|
| CCTV clips | `../clips/CAM *.mp4` | Live stream input |
| Store layout | `../data-provided/` (XLSX) | Zone design reference |
| POS CSV | `../data-provided/Brigade_Bangalore_*.csv` | Transaction correlation |
| Sample events (provider) | `data/sample_events.jsonl` | Entry/exit, zones, queue events |
| Legacy sample events | `data/events.jsonl` | Fallback seed |
| POS sample (provider) | `data/pos_sample.csv` | Line-item orders → basket aggregation |
| Legacy POS | `data/pos_transactions.csv` | Fallback seed |
| Zones | `data/zones.json` | Polygon definitions |
| Challenge docs | `../docs-creitia/` | Evaluation criteria |

---

## Testing

```bash
cd store-intelligence
source .venv/bin/activate   # if using venv

pytest                          # all tests
pytest tests/test_visitor_identity.py -v
pytest tests/test_staff_registry.py -v
pytest tests/test_metrics.py -v
```

---

## Docker

```bash
docker compose up --build
```

| Service | URL |
|---------|-----|
| API | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| Dashboard | http://localhost:5173 |

Ensure `../clips` is mounted (configured in `docker-compose.yml`).

---

## Troubleshooting

### `uvicorn: command not found`
Use the module form:
```bash
python3 -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Or add `~/Library/Python/3.9/bin` to your PATH.

### `Address already in use` on port 8000
Another process (often **Supabase Kong** via Docker) may occupy `localhost:8000`. Bind FastAPI to `127.0.0.1:8000` and use the Vite proxy (empty `VITE_API_URL` in `web/.env`).

### Blank React dashboard
1. Confirm API is running: `curl http://127.0.0.1:8000/health`
2. Restart Vite after changing `web/.env`
3. Check browser console for failed fetches

### Staff counted incorrectly
- People **outside** the entry line should show `OUTSIDE`, not `STAFF`
- Staff count is **deduplicated** store-wide via body signature
- Tune entry line: `CAMERA_MAP["CAM_3"].entry_line_y`

### Face models missing
```bash
python3 -c "from pipeline.face_recognizer import ensure_models; ensure_models()"
```

### YOLO slow on first run
First inference downloads `yolov8n.pt` (~6 MB) and may take 30–60 s on CPU. Five simultaneous cameras are CPU-intensive; expect ~5–15 fps processing per stream.

### Supabase errors
- Verify `SI_SUPABASE_URL` and `SI_SUPABASE_KEY` in `.env`
- Run `supabase/schema.sql` and migration if tables are missing
- Check `/live/status` endpoint

---

## Privacy & compliance

Face recognition and visitor profiling require appropriate **legal basis**, signage, and data retention policies for your jurisdiction. This codebase:

- Stores **embeddings** (numeric vectors), not raw face images, in `visitor_profiles`
- Retains profiles for **30 days** by default (`SI_PROFILE_RETENTION_DAYS`)
- Keeps the Supabase **service role key** server-side only

Review and adjust retention, consent, and access controls before production deployment.

---

## Documentation

| File | Description |
|------|-------------|
| [docs/DESIGN.md](docs/DESIGN.md) | System design and data flow |
| [docs/CHOICES.md](docs/CHOICES.md) | Technology trade-offs |
| [supabase/schema.sql](supabase/schema.sql) | Full database schema |
| [supabase/migration_face_recognition.sql](supabase/migration_face_recognition.sql) | Face recognition migration |

---

## Stack

| Layer | Technology |
|-------|------------|
| Detection | YOLOv8n (Ultralytics) |
| Tracking | ByteTrack (supervision) |
| Face | OpenCV YuNet + SFace |
| Video | OpenCV, MJPEG streaming |
| Backend | FastAPI, Uvicorn, WebSocket |
| Database | Supabase (PostgreSQL + Realtime) |
| Frontend | React 18, TypeScript, Vite |
| Legacy UI | Streamlit (`dashboard/app.py`) |

---

## License

Internal Purplle project — Brigade Road store intelligence challenge.
