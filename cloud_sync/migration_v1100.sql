-- Ash Upwork Job Hunter v1.10.0 Migration
-- Adds highlighted category column ('Documentary', 'SaaS Video', or '') to jobs table.
ALTER TABLE jobs ADD COLUMN category TEXT DEFAULT '';
