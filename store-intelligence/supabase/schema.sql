-- Store Intelligence Platform — Supabase schema
-- Run in Supabase SQL Editor

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS stores (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  city TEXT DEFAULT 'Bangalore',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cameras (
  id TEXT PRIMARY KEY,
  store_id TEXT REFERENCES stores(id),
  camera_type TEXT NOT NULL,
  label TEXT,
  video_path TEXT,
  zones TEXT[] DEFAULT '{}',
  is_active BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS shelf_zones (
  id TEXT PRIMARY KEY,
  store_id TEXT REFERENCES stores(id),
  zone_id TEXT NOT NULL,
  label TEXT NOT NULL,
  category TEXT NOT NULL,
  brands TEXT[] DEFAULT '{}',
  polygon JSONB,
  color TEXT DEFAULT '#6366f1'
);

CREATE TABLE IF NOT EXISTS visitor_sessions (
  session_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  store_id TEXT REFERENCES stores(id),
  visitor_id TEXT NOT NULL,
  track_ids INT[] DEFAULT '{}',
  visit_type TEXT DEFAULT 'solo' CHECK (visit_type IN ('solo', 'group')),
  group_id TEXT,
  group_size INT DEFAULT 1,
  is_staff BOOLEAN DEFAULT FALSE,
  entry_time TIMESTAMPTZ,
  exit_time TIMESTAMPTZ,
  billing_time TIMESTAMPTZ,
  purchase_time TIMESTAMPTZ,
  entry_to_purchase_seconds INT,
  purchase_flag BOOLEAN DEFAULT FALSE,
  basket_value NUMERIC(12,2),
  zones_visited TEXT[] DEFAULT '{}',
  status TEXT DEFAULT 'active' CHECK (status IN ('active', 'completed', 'abandoned')),
  is_returning BOOLEAN DEFAULT FALSE,
  visit_count INT DEFAULT 1,
  recognition_method TEXT DEFAULT 'new',
  recognition_confidence REAL DEFAULT 0.0,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS events (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  event_id TEXT UNIQUE NOT NULL,
  store_id TEXT REFERENCES stores(id),
  camera_id TEXT REFERENCES cameras(id),
  visitor_id TEXT,
  session_id UUID REFERENCES visitor_sessions(session_id),
  event_type TEXT NOT NULL,
  timestamp TIMESTAMPTZ NOT NULL,
  zone_id TEXT,
  shelf_category TEXT,
  dwell_ms INT DEFAULT 0,
  is_staff BOOLEAN DEFAULT FALSE,
  visit_type TEXT,
  group_size INT,
  queue_depth INT,
  confidence REAL DEFAULT 0.0,
  metadata JSONB DEFAULT '{}',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS queue_snapshots (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  store_id TEXT REFERENCES stores(id),
  camera_id TEXT,
  queue_depth INT NOT NULL,
  wait_estimate_seconds INT,
  timestamp TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS live_tracks (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  store_id TEXT,
  camera_id TEXT,
  track_id INT NOT NULL,
  visitor_id TEXT,
  bbox JSONB NOT NULL,
  is_staff BOOLEAN DEFAULT FALSE,
  visit_type TEXT,
  zone_id TEXT,
  confidence REAL,
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(camera_id, track_id)
);

CREATE TABLE IF NOT EXISTS visitor_profiles (
  visitor_id TEXT PRIMARY KEY,
  store_id TEXT REFERENCES stores(id),
  visit_count INT DEFAULT 1,
  first_seen TIMESTAMPTZ,
  last_seen TIMESTAMPTZ,
  face_embedding JSONB,
  body_signature JSONB,
  recognition_method TEXT DEFAULT 'new',
  last_confidence REAL DEFAULT 0.0,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_visitor_profiles_store ON visitor_profiles(store_id, last_seen DESC);
CREATE INDEX IF NOT EXISTS idx_visitor_profiles_returning ON visitor_profiles(store_id, visit_count DESC);

CREATE TABLE IF NOT EXISTS transactions (
  transaction_id TEXT PRIMARY KEY,
  store_id TEXT REFERENCES stores(id),
  order_id TEXT,
  timestamp TIMESTAMPTZ NOT NULL,
  basket_value NUMERIC(12,2) NOT NULL,
  visitor_id TEXT,
  session_id UUID REFERENCES visitor_sessions(session_id),
  metadata JSONB DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS daily_metrics (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  store_id TEXT REFERENCES stores(id),
  metric_date DATE NOT NULL,
  unique_visitors INT DEFAULT 0,
  solo_visitors INT DEFAULT 0,
  group_visitors INT DEFAULT 0,
  staff_count INT DEFAULT 0,
  entries INT DEFAULT 0,
  exits INT DEFAULT 0,
  conversions INT DEFAULT 0,
  conversion_rate REAL DEFAULT 0,
  avg_dwell_seconds REAL DEFAULT 0,
  avg_entry_to_purchase_seconds REAL DEFAULT 0,
  peak_queue_depth INT DEFAULT 0,
  revenue NUMERIC(14,2) DEFAULT 0,
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(store_id, metric_date)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_events_store_ts ON events(store_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);
CREATE INDEX IF NOT EXISTS idx_sessions_store ON visitor_sessions(store_id, entry_time DESC);
CREATE INDEX IF NOT EXISTS idx_live_tracks_camera ON live_tracks(camera_id, updated_at DESC);

-- Realtime
ALTER PUBLICATION supabase_realtime ADD TABLE events;
ALTER PUBLICATION supabase_realtime ADD TABLE visitor_sessions;
ALTER PUBLICATION supabase_realtime ADD TABLE queue_snapshots;
ALTER PUBLICATION supabase_realtime ADD TABLE live_tracks;

-- Seed Brigade Road
INSERT INTO stores (id, name, city) VALUES ('ST1008', 'Brigade Road', 'Bangalore')
ON CONFLICT (id) DO NOTHING;

INSERT INTO cameras (id, store_id, camera_type, label, zones) VALUES
  ('CAM_3', 'ST1008', 'ENTRY', 'Entrance', ARRAY['ENTRANCE']),
  ('CAM_1', 'ST1008', 'FLOOR', 'Skincare Floor', ARRAY['SKINCARE']),
  ('CAM_2', 'ST1008', 'FLOOR', 'Makeup Floor', ARRAY['MAKEUP', 'HAIRCARE']),
  ('CAM_5', 'ST1008', 'BILLING', 'Cash Counter', ARRAY['BILLING']),
  ('CAM_4', 'ST1008', 'STAFF', 'Back Office', ARRAY['BACK_OFFICE'])
ON CONFLICT (id) DO NOTHING;

INSERT INTO shelf_zones (id, store_id, zone_id, label, category, brands, color) VALUES
  ('sz_entrance', 'ST1008', 'ENTRANCE', 'Entrance', 'entry', '{}', '#94a3b8'),
  ('sz_skincare', 'ST1008', 'SKINCARE', 'Skincare / K-Beauty', 'skincare', ARRAY['TFS','GV','DermDoc','Minimalist','Aqualogica'], '#22c55e'),
  ('sz_makeup', 'ST1008', 'MAKEUP', 'Makeup Wall', 'makeup', ARRAY['Maybelline','Faces','Lakme','NY Bae','Swiss Beauty'], '#f97316'),
  ('sz_haircare', 'ST1008', 'HAIRCARE', 'Haircare', 'haircare', ARRAY['Alps Goodness','Lo''real'], '#eab308'),
  ('sz_billing', 'ST1008', 'BILLING', 'Billing Counter', 'billing', '{}', '#3b82f6')
ON CONFLICT (id) DO NOTHING;
