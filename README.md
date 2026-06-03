# Real-Time Store Intelligence Platform

[![Repository](https://img.shields.io/badge/GitHub-Real--Time--Store--Intelligence--Platform-181717?logo=github)](https://github.com/manasjadhav0086/Real-Time-Store-Intelligence-Platform)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109%2B-009688)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)

End-to-end retail analytics platform that turns CCTV footage into structured store intelligence: footfall, zone dwell, billing queue, conversion funnel, returning customers, and POS correlation. Built for the **Purplle Brigade Road (ST1008)** proof of concept.

---

## Table of Contents

- [Overview](#overview)
- [Key Capabilities](#key-capabilities)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Repository Structure](#repository-structure)
- [Computer Vision Pipeline](#computer-vision-pipeline)
- [Data Model](#data-model)
- [API Surface](#api-surface)
- [Dashboard](#dashboard)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Docker Deployment](#docker-deployment)
- [Configuration](#configuration)
- [Testing](#testing)
- [Privacy & Compliance](#privacy--compliance)
- [Documentation](#documentation)
- [License](#license)

---

## Overview

The platform ingests in-store camera feeds (live loops from MP4 clips or batch video files), runs person detection and multi-object tracking, classifies **staff vs visitors**, recognizes **returning customers**, maps movement to **shelf zones**, and emits typed retail events. Events are persisted in **Supabase (PostgreSQL)** and exposed through a **FastAPI** backend with **MJPEG** overlays and **WebSocket** updates. Operators use a **React** dashboard for real-time KPIs, funnel analytics, POS revenue, and session inspection.

| Attribute | Value |
|-----------|--------|
| **Store** | Purplle — Brigade Road, Bangalore |
| **Store ID** | `ST1008` |
| **Deployment** | Local dev, Docker Compose, or cloud-ready containers |
| **Primary data store** | Supabase PostgreSQL + Realtime |

---

## Key Capabilities

| Domain | Features |
|--------|----------|
| **Live video** | Multi-camera MJPEG streams with YOLOv8n + ByteTrack overlays |
| **People analytics** | Staff / visitor / outside gate; solo vs group; cross-camera staff deduplication |
| **Customer identity** | Returning visitor matching (OpenCV YuNet + SFace face embeddings, body HSV fallback) |
| **Journey** | Entry → zone browse → billing queue → purchase → exit funnel |
| **Zones** | Normalized polygon mapping (skincare, makeup, haircare, billing, entrance) |
| **Operations** | Queue depth and wait estimates; anomaly detection; POS transaction correlation |
| **Integrations** | Provider sample JSONL + CSV; optional Supabase Realtime in the browser |

---

## System Architecture

### High-level diagram

```mermaid
flowchart TB
    subgraph Sources["Data sources"]
        CCTV["CCTV clips (clips/)"]
        POS["POS CSV (data-provided/)"]
        JSONL["Sample events JSONL"]
    end

    subgraph CV["Computer vision layer (pipeline/ + app/streaming.py)"]
        YOLO["YOLOv8n detection"]
        BT["ByteTrack tracking"]
        STAFF["Uniform / zone staff detection"]
        FACE["Face + body identity"]
        ZONES["Zone mapper"]
        EVT["Event generator"]
        YOLO --> BT --> STAFF
        BT --> FACE
        BT --> ZONES --> EVT
    end

    subgraph API["Application layer (app/)"]
        FAST["FastAPI REST"]
        WS["WebSocket /ws/events"]
        MJPEG["MJPEG /streams/*/mjpeg"]
        ANALYTICS["Metrics · Funnel · Heatmap · Behavior"]
    end

    subgraph Store["Persistence"]
        SB["Supabase PostgreSQL"]
        RT["Supabase Realtime"]
    end

    subgraph UI["Presentation"]
        REACT["React dashboard (web/)"]
        NGINX["Nginx (Docker prod)"]
        REACT --> NGINX
    end

    CCTV --> CV
    CV --> FAST
    EVT --> SB
    FAST --> SB
    SB --> RT
    FAST --> WS
    FAST --> MJPEG
    NGINX --> FAST
    REACT --> NGINX
    POS --> FAST
    JSONL --> FAST
```

### Runtime modes

| Mode | Entry point | Use case |
|------|-------------|----------|
| **Live streaming** | `app/streaming.py` → `POST /streams/start` | Loop CCTV clips with real-time overlays and Supabase sync |
| **Batch pipeline** | `python -m pipeline.run_pipeline <video>` | Offline processing → JSONL → `POST /events/ingest` |
| **Analytics API** | `app/metrics.py`, `funnel.py`, `behavior_analytics.py` | On-demand KPIs from Supabase + provider fallbacks |

### Request flow (dashboard)

```mermaid
sequenceDiagram
    participant Browser as React dashboard
    participant Nginx as Nginx (Docker)
    participant API as FastAPI
    participant DB as Supabase

    Browser->>Nginx: GET /live/dashboard
    Nginx->>API: Proxy
    API->>DB: Query events, sessions, POS
    DB-->>API: Rows
    API-->>Browser: Aggregated KPIs

    Browser->>Nginx: WS /ws/events
    Nginx->>API: Upgrade
    API-->>Browser: Live stats + events

    Browser->>Nginx: GET /streams/CAM_3/mjpeg
    Nginx->>API: Stream
    API-->>Browser: Annotated frames
```

---

## Technology Stack

| Layer | Technology | Role |
|-------|------------|------|
| **Detection** | [Ultralytics YOLOv8n](https://github.com/ultralytics/ultralytics) | Person detection |
| **Tracking** | [Supervision](https://github.com/roboflow/supervision) ByteTrack | Multi-object IDs |
| **Face** | OpenCV YuNet + SFace (ONNX) | Returning customer embeddings |
| **Video I/O** | OpenCV | Frame decode, MJPEG encode |
| **Backend** | FastAPI, Uvicorn, Pydantic | REST, WebSocket, validation |
| **Database** | Supabase (PostgreSQL + Realtime) | Events, sessions, profiles, queue |
| **Frontend** | React 18, TypeScript, Vite, Recharts | Operations dashboard |
| **Legacy UI** | Streamlit (`store-intelligence/dashboard/`) | Optional analytics UI |
| **Containers** | Docker Compose, Nginx | Production-style local deploy |

---

## Repository Structure

```text
Real-Time-Store-Intelligence-Platform/
├── store-intelligence/          # Main application
│   ├── app/                     # FastAPI backend
│   │   ├── main.py              # App entry, core REST routes
│   │   ├── streaming.py         # LiveStreamProcessor, StreamManager
│   │   ├── routes_streaming.py  # MJPEG, WebSocket, /streams/*
│   │   ├── routes_live.py       # Supabase proxy (/live/*)
│   │   ├── routes_dashboard.py  # Aggregated dashboard payload
│   │   ├── routes_assets.py     # Manifest, layout, zones
│   │   ├── metrics.py           # Footfall, conversion, dwell
│   │   ├── funnel.py            # Journey funnel
│   │   ├── behavior_analytics.py
│   │   └── supabase_*.py        # Client + repository
│   ├── pipeline/                # Offline / shared CV modules
│   │   ├── detect.py            # YOLO wrapper
│   │   ├── track.py             # ByteTrack
│   │   ├── face_recognizer.py   # YuNet + SFace
│   │   ├── visitor_identity.py  # Returning customer logic
│   │   ├── staff_registry.py    # Cross-camera staff dedup
│   │   ├── session_manager.py   # Entry / exit sessions
│   │   └── run_pipeline.py      # Batch orchestrator
│   ├── web/                     # React + Vite SPA
│   │   └── src/
│   │       ├── components/      # CameraGrid, FunnelChart, etc.
│   │       ├── hooks/           # useLiveData, useDashboard
│   │       └── lib/api.ts       # API client
│   ├── supabase/                # schema.sql + migrations
│   ├── data/                    # zones.json, cameras.json, samples
│   ├── tests/                   # pytest suite
│   ├── docker-compose.yml
│   ├── Dockerfile
│   └── requirements.txt
├── clips/                       # CCTV MP4s (gitignored) + layout PNGs
├── data-provided/               # Challenge sample events + POS CSV
└── docs-creitia/                # Problem statement & evaluation PDFs
```

---

## Computer Vision Pipeline

### Live path (`app/streaming.py`)

1. **Decode** video from `clips/` (per `data/store_manifest.json`).
2. **Detect** persons with YOLOv8n (configurable `SI_YOLO_IMGSZ`, confidence).
3. **Track** with ByteTrack; throttle inference via `SI_STREAM_DETECT_EVERY_N`.
4. **Gate** entry camera: above `entry_line_y` → `OUTSIDE` (excluded from counts).
5. **Classify** staff (black-uniform heuristic, back-office camera) vs visitor.
6. **Group** solo / group at entry; **match** returning profiles (face / body).
7. **Map** bounding boxes to zones (`data/zones.json` polygons).
8. **Emit** `ENTRY`, `EXIT`, `ZONE_ENTER`, `ZONE_DWELL`, `BILLING_QUEUE_JOIN`, `RETURNING_CUSTOMER`, etc.
9. **Persist** to Supabase; push stats over WebSocket; serve MJPEG with labels.

### Batch path (`pipeline/run_pipeline.py`)

```bash
cd store-intelligence
python -m pipeline.run_pipeline path/to/footage.mp4 --store-id ST1008 --camera-id CAM_1
curl -X POST http://127.0.0.1:8000/events/ingest -H "Content-Type: application/json" -d @events.json
```

### Overlay legend

| Label | Meaning |
|-------|---------|
| `OUTSIDE` | Outside store glass line (entry camera only) |
| `STAFF` | Employee (deduplicated store-wide) |
| `VISITOR · SOLO` | New solo customer |
| `VISITOR · GROUP` | Group visit |
| `VISITOR · RETURNING` | Matched repeat visitor |

### Camera roles (Brigade Road POC)

| Camera ID | Role | Analytics |
|-----------|------|-----------|
| `CAM_3` | Entry | Line crossing, solo/group, returning ID |
| `CAM_1`, `CAM_2`, `CAM_4` | Floor / zones | Shelf dwell, heatmap |
| `CAM_5` | Billing | Queue depth, conversion proxy |

Clip filenames are defined in `store-intelligence/data/store_manifest.json`.

---

## Data Model

Supabase schema: `store-intelligence/supabase/schema.sql`

```mermaid
erDiagram
    stores ||--o{ cameras : has
    stores ||--o{ events : has
    stores ||--o{ visitor_sessions : has
    stores ||--o{ visitor_profiles : has
    stores ||--o{ queue_snapshots : has
    visitor_sessions ||--o{ events : generates
    cameras ||--o{ events : captures

    stores {
        text id PK
        text name
        text city
    }
    events {
        text event_id UK
        text event_type
        timestamptz timestamp
        text zone_id
        jsonb metadata
    }
    visitor_sessions {
        uuid session_id PK
        text visitor_id
        text visit_type
        boolean purchase_flag
    }
    visitor_profiles {
        text visitor_id PK
        jsonb face_embedding
        jsonb body_signature
        int visit_count
    }
```

### Event types

| Type | Description |
|------|-------------|
| `ENTRY` / `EXIT` | Store boundary crossing |
| `RETURNING_CUSTOMER` | Repeat visitor recognized |
| `REENTRY` | Same-day return within re-entry window |
| `ZONE_ENTER` / `ZONE_DWELL` | Shelf zone activity |
| `BILLING_QUEUE_JOIN` | Queue depth update |
| `STAFF_FLAG` | Staff identified (batch pipeline) |

---

## API Surface

Interactive OpenAPI docs: **http://127.0.0.1:8000/docs**

### Streaming & live

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | API health and feed staleness |
| `GET` | `/streams` | Camera list and stream metadata |
| `POST` | `/streams/start` | Start live processors |
| `GET` | `/streams/stats` | Live KPI counters |
| `GET` | `/streams/{camera_id}/mjpeg` | Annotated MJPEG feed |
| `WS` | `/ws/events` | Real-time events and stats |
| `GET` | `/live/events` | Recent events (Supabase) |
| `GET` | `/live/sessions` | Visitor sessions |
| `GET` | `/live/dashboard` | Aggregated dashboard payload |
| `GET` | `/live/returning-customers` | Visitor profiles |
| `GET` | `/live/status` | Supabase connectivity |

### Analytics

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/events/ingest` | Idempotent batch event ingest |
| `GET` | `/stores/{id}/metrics` | Footfall, conversion, dwell, queue |
| `GET` | `/stores/{id}/funnel` | Entry → purchase funnel |
| `GET` | `/stores/{id}/behavior` | Journey and demographic analytics |
| `GET` | `/stores/{id}/heatmap` | Zone intensity |
| `GET` | `/stores/{id}/anomalies` | Operational anomalies |
| `GET` | `/stores/{id}/pos/summary` | POS revenue summary |
| `GET` | `/assets/manifest` | Store manifest and clip inventory |

---

## Dashboard

React app (`store-intelligence/web/`) — Purplle-branded operations UI.

| Section | Content |
|---------|---------|
| **Overview** | KPIs, Supabase status, quick funnel |
| **Live cameras** | MJPEG grid with detection overlays |
| **Analytics** | Conversion funnel, queue, shelf heatmap |
| **POS & revenue** | Orders, revenue, brands, hourly chart |
| **Customers** | Returning profiles and sessions |
| **Data & events** | Live event stream |

**URLs**

| Environment | Dashboard | API |
|-------------|-----------|-----|
| Local dev (Vite) | http://localhost:5173 | http://127.0.0.1:8000 |
| Docker Compose | http://localhost:5173 | http://localhost:8000 |

---

## Prerequisites

- **Python** 3.9+ (3.10+ recommended)
- **Node.js** 18+ and npm
- **Docker** & Docker Compose (optional, recommended)
- **Supabase** project ([supabase.com](https://supabase.com)) — run `supabase/schema.sql` in the SQL Editor
- **CCTV clips** in `clips/` (see `clips/README.md`; MP4s are not in Git)
- ~2 GB disk for Python deps, YOLO weights, and face ONNX models

---

## Quick Start

### 1. Clone and configure

```bash
git clone https://github.com/manasjadhav0086/Real-Time-Store-Intelligence-Platform.git
cd Real-Time-Store-Intelligence-Platform
```

Copy CCTV MP4 files into `clips/` (see `clips/README.md`).

```bash
cd store-intelligence
cp .env.example .env
cp web/.env.example web/.env
```

Edit `.env` with your Supabase credentials:

```env
SI_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SI_SUPABASE_KEY=your-service-role-key
SI_CLIPS_DIR=../clips
SI_DEFAULT_STORE_ID=ST1008
```

> Use the **service role** key on the backend only. Never commit `.env` files.

### 2. Supabase setup

1. Create a project at [supabase.com](https://supabase.com).
2. Run `store-intelligence/supabase/schema.sql` in the SQL Editor.
3. If upgrading an existing DB, also run:
   - `supabase/migration_face_recognition.sql`
   - `supabase/migration_transactions_metadata.sql`

### 3. Backend

```bash
cd store-intelligence
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

First run downloads **YOLOv8n** weights (~6 MB). Face models download to `store-intelligence/models/` on first recognition run.

### 4. Frontend

```bash
cd store-intelligence/web
npm install
npm run dev
```

Leave `VITE_API_URL` empty in `web/.env` so the Vite dev proxy forwards API calls to `127.0.0.1:8000`.

### 5. Start live streams

The dashboard calls `POST /streams/start` on load, or manually:

```bash
curl -X POST http://127.0.0.1:8000/streams/start
```

---

## Docker Deployment

```bash
cd store-intelligence
cp .env.example .env   # add Supabase keys
docker compose up --build -d
```

| Service | Port | Description |
|---------|------|-------------|
| `api` | 8000 | FastAPI + CV streaming |
| `web` | 5173 | Nginx serving React build (proxies API routes) |

```bash
docker compose ps
docker compose logs -f api
docker compose down
```

Volumes: `./data` → `/app/data`, `../clips` → `/app/clips`.

---

## Configuration

Backend variables use the `SI_` prefix (see `store-intelligence/.env.example`).

| Variable | Default | Description |
|----------|---------|-------------|
| `SI_SUPABASE_URL` | — | Supabase project URL |
| `SI_SUPABASE_KEY` | — | Service role key |
| `SI_CLIPS_DIR` | `../clips` | CCTV MP4 directory |
| `SI_DEFAULT_STORE_ID` | `ST1008` | Store identifier |
| `SI_REENTRY_WINDOW_MINUTES` | `15` | Short-term re-entry window |
| `SI_PROFILE_RETENTION_DAYS` | `30` | Visitor profile retention |
| `SI_FACE_MATCH_THRESHOLD` | `0.52` | Face similarity threshold |
| `SI_BODY_MATCH_THRESHOLD` | `0.72` | Body signature threshold |
| `SI_STREAM_DETECT_EVERY_N` | `2` | Run YOLO every N frames (CPU tuning) |
| `SI_CORS_ORIGINS` | `http://localhost:5173,...` | Allowed CORS origins |

Zone polygons: `store-intelligence/data/zones.json`  
Camera manifest: `store-intelligence/data/store_manifest.json`

---

## Testing

```bash
cd store-intelligence
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pytest
pytest tests/test_visitor_identity.py -v
pytest tests/test_metrics.py -v
```

---

## Privacy & Compliance

Face recognition and visitor profiling require appropriate legal basis, signage, and retention policies for your jurisdiction. This codebase:

- Stores **numeric embeddings**, not raw face images, in `visitor_profiles`
- Retains profiles for **30 days** by default (`SI_PROFILE_RETENTION_DAYS`)
- Keeps the Supabase **service role key** server-side only

Review consent, access controls, and retention before production deployment.

---

## Documentation

| Document | Location |
|----------|----------|
| Detailed app README | [`store-intelligence/README.md`](store-intelligence/README.md) |
| System design | [`store-intelligence/docs/DESIGN.md`](store-intelligence/docs/DESIGN.md) |
| Engineering trade-offs | [`store-intelligence/docs/CHOICES.md`](store-intelligence/docs/CHOICES.md) |
| Database schema | [`store-intelligence/supabase/schema.sql`](store-intelligence/supabase/schema.sql) |
| CCTV clip setup | [`clips/README.md`](clips/README.md) |

---

## Troubleshooting

| Issue | Resolution |
|-------|------------|
| `uvicorn` not found | `python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` |
| Port 8000 in use | Bind to `127.0.0.1`; use empty `VITE_API_URL` with Vite proxy |
| Blank dashboard | Confirm API: `curl http://127.0.0.1:8000/health` |
| Staff counted outside store | Tune `entry_line_y` in `app/streaming.py` for `CAM_3` |
| Face models missing | `python -c "from pipeline.face_recognizer import ensure_models; ensure_models()"` |
| Slow first inference | YOLO download + CPU; reduce cameras or increase `SI_STREAM_DETECT_EVERY_N` |
| Supabase errors | Verify `.env`; run schema SQL; check `GET /live/status` |

---

## License

Internal Purplle project — Brigade Road store intelligence challenge.

---

<p align="center">
  <strong>Real-Time Store Intelligence Platform</strong><br>
  <a href="https://github.com/manasjadhav0086/Real-Time-Store-Intelligence-Platform">github.com/manasjadhav0086/Real-Time-Store-Intelligence-Platform</a>
</p>
