-- Add metadata column for POS brand breakdown (existing projects)
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS metadata JSONB DEFAULT '{}';
