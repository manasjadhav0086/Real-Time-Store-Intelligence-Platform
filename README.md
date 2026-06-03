# Purplle — Store Intelligence (Brigade Road POC)

Monorepo for the Purplle retail analytics proof of concept.

## Layout

| Path | Contents |
|------|----------|
| `store-intelligence/` | FastAPI backend, React dashboard, Supabase schema, YOLO streaming |
| `clips/` | CCTV sample videos + store layout PNGs (MP4s kept locally — see `clips/README.md`) |
| `data-provided/` | Sample events JSONL + POS transactions CSV |
| `docs-creitia/` | Challenge problem statement and evaluation PDFs |

## Quick start

```bash
# 1. Place CCTV MP4 files in clips/ (see clips/README.md)

# 2. Backend
cd store-intelligence
cp .env.example .env   # add Supabase keys
pip install -r requirements.txt
python3 -m uvicorn app.main:app --reload --port 8000

# 3. Frontend
cd web && npm install && npm run dev
```

Dashboard: http://localhost:5173

## Data paths

The app reads `../clips/` and `../data-provided/` relative to `store-intelligence/` (configured in `data/store_manifest.json`).
