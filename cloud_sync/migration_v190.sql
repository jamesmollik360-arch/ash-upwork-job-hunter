-- Ash Upwork Job Hunter v1.9.0 Migration
-- Adds proposal count tier and full original job description to jobs table.
ALTER TABLE jobs ADD COLUMN proposals_count TEXT DEFAULT '';
ALTER TABLE jobs ADD COLUMN description TEXT DEFAULT '';
