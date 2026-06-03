# Engineering Choices

## 1. Detection Model — YOLOv8n

### Alternatives Considered
- **YOLOv8s/m** — higher accuracy, slower inference
- **SSD MobileNet** — lighter but lower accuracy on occluded persons
- **RT-DETR** — transformer-based, heavier deployment footprint

### AI Recommendation
Use YOLOv8n for edge-compatible real-time detection on store CCTV (25–30 FPS target).

### Final Decision
**YOLOv8n** with `min_confidence=0.15` to avoid silently dropping detections.

### Tradeoffs
| Pro | Con |
|-----|-----|
| Fast inference on CPU/GPU | Lower accuracy on distant/occluded persons |
| Well-supported via Ultralytics | Model download on first run (~6 MB) |
| Person class filtering built-in | Requires OpenCV + PyTorch stack |

---

## 2. Event Schema Design

### Alternatives Considered
- **Flat CSV logs** — simple but no nested metadata
- **Protobuf** — efficient but harder to debug
- **CloudEvents spec** — standardized but over-engineered for pilot

### AI Recommendation
JSON with strict Pydantic validation; JSONL for pipeline output, SQLite for queryable storage.

### Final Decision
Unified schema across pipeline, JSONL, API, and DB with `event_id` UUID deduplication.

### Tradeoffs
| Pro | Con |
|-----|-----|
| Human-readable audit trail | Larger storage vs binary formats |
| Idempotent ingestion | Schema evolution requires migration |
| Partial success on batch ingest | JSONL can grow large without rotation |

---

## 3. API Architecture — FastAPI + SQLite

### Alternatives Considered
- **Flask + PostgreSQL** — mature but heavier ops
- **Django REST** — full ORM overhead for read-heavy analytics
- **Serverless (Lambda)** — cold starts bad for dashboard polling

### AI Recommendation
FastAPI for async-capable endpoints, auto OpenAPI docs, Pydantic validation. SQLite for single-command Docker deployment.

### Final Decision
**FastAPI** intelligence layer with **SQLAlchemy** ORM and **SQLite** file DB at `data/store_intelligence.db`.

### Tradeoffs
| Pro | Con |
|-----|-----|
| `docker compose up` just works | SQLite not ideal for multi-store production scale |
| OpenAPI at `/docs` | Write concurrency limited |
| Structured logging middleware | Needs migration path to PostgreSQL later |

---

## 4. Tracking — ByteTrack via Supervision

### Alternatives Considered
- **DeepSORT** — better ReID, heavier
- **Simple IOU tracker** — fast but frequent ID switches
- **Norfair** — good API but less ecosystem support

### Final Decision
**ByteTrack** (via `supervision` library) for balance of speed and identity persistence.

### Tradeoffs
| Pro | Con |
|-----|-----|
| State-of-art MOT performance | Depends on detection quality |
| Low compute overhead | ID switches still possible in dense crowds |

---

## 5. Zone Mapping — Normalized Polygons

### Alternatives Considered
- **Pixel coordinates per camera** — accurate but not portable
- **Homography from floor plan** — precise but needs calibration per install
- **Grid cells** — simple but loses brand-level granularity

### Final Decision
Normalized polygons derived from **Brigade Road store layout** (`data/zones.json`), aligned to SKINCARE/MAKEUP/HAIRCARE/BILLING/ENTRANCE zones.

### Tradeoffs
| Pro | Con |
|-----|-----|
| Works across resolutions | Requires per-camera calibration for production accuracy |
| Directly maps to layout brands | Overhead cameras may need homography refinement |

---

## 6. Dashboard — Streamlit

### Alternatives Considered
- **React + D3** — fully custom, longer build
- **Grafana** — great for time-series, weak for funnel viz
- **Plotly Dash** — similar to Streamlit, steeper callback model

### Final Decision
**Streamlit** with 5-second auto-refresh polling FastAPI.

### Tradeoffs
| Pro | Con |
|-----|-----|
| Rapid development | Not ideal for 100+ concurrent users |
| Native chart components | Full page rerun on refresh |
