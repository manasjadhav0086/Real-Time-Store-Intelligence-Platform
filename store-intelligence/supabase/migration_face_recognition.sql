-- Migration: face recognition + returning customer support
-- Run in Supabase SQL Editor if schema already deployed

ALTER TABLE visitor_sessions
  ADD COLUMN IF NOT EXISTS is_returning BOOLEAN DEFAULT FALSE,
  ADD COLUMN IF NOT EXISTS visit_count INT DEFAULT 1,
  ADD COLUMN IF NOT EXISTS recognition_method TEXT DEFAULT 'new',
  ADD COLUMN IF NOT EXISTS recognition_confidence REAL DEFAULT 0.0;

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
