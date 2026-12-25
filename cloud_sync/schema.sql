-- Ash Upwork Job Hunter v1.3.0 — Multi-User Cloudflare D1 Schema
-- Strict per-user isolation: every data table is keyed & indexed by user_id.

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    pc_secret_hash TEXT NOT NULL,
    mobile_token_hash TEXT DEFAULT '',
    pairing_code TEXT UNIQUE,
    pairing_expires_at TEXT DEFAULT '',
    display_name TEXT DEFAULT '',
    last_pc_sync_at TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    user_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    title TEXT NOT NULL,
    budget TEXT DEFAULT '',
    niche TEXT DEFAULT '',
    country TEXT DEFAULT 'Unknown',
    connects INTEGER,
    warnings_json TEXT DEFAULT '[]',
    bangla_summary TEXT DEFAULT '[]',
    portfolio_note TEXT DEFAULT '',
    cover_letter TEXT DEFAULT '',
    screening_answers_json TEXT DEFAULT '[]',
    attachments_json TEXT DEFAULT '[]',
    apply_url TEXT DEFAULT '',
    details_url TEXT DEFAULT '',
    status TEXT DEFAULT 'new',
    posted_at TEXT DEFAULT '',
    proposals_count TEXT DEFAULT '',
    description TEXT DEFAULT '',
    category TEXT DEFAULT '',
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, job_id)
);

CREATE TABLE IF NOT EXISTS proposals (
    user_id TEXT NOT NULL,
    proposal_id TEXT NOT NULL,
    job_id TEXT DEFAULT '',
    job_title TEXT NOT NULL,
    status TEXT DEFAULT 'sent',
    client_viewed INTEGER,
    last_message_at TEXT DEFAULT '',
    cover_letter_sent TEXT DEFAULT '',
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, proposal_id)
);

CREATE TABLE IF NOT EXISTS portfolio_items (
    user_id TEXT NOT NULL,
    id INTEGER NOT NULL,
    title TEXT NOT NULL,
    niche TEXT DEFAULT 'General',
    url TEXT NOT NULL,
    item_type TEXT DEFAULT 'folder',
    keywords TEXT DEFAULT '',
    is_ai_video INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, id)
);

CREATE TABLE IF NOT EXISTS remote_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    action_type TEXT NOT NULL,
    job_id TEXT DEFAULT '',
    payload_json TEXT DEFAULT '{}',
    processed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rejected_jobs (
    user_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    title TEXT NOT NULL,
    budget TEXT DEFAULT '',
    country TEXT DEFAULT 'Unknown',
    connects INTEGER,
    reject_stage TEXT DEFAULT 'Stage 1',
    reject_reason TEXT NOT NULL,
    details_url TEXT DEFAULT '',
    rejected_at TEXT NOT NULL,
    PRIMARY KEY (user_id, job_id)
);

CREATE TABLE IF NOT EXISTS pc_status (
    user_id TEXT PRIMARY KEY,
    scanner_paused INTEGER NOT NULL DEFAULT 0,
    scan_in_progress INTEGER NOT NULL DEFAULT 0,
    next_scan_at TEXT DEFAULT '',
    today_api_cost REAL NOT NULL DEFAULT 0.0,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_users_pc_hash ON users(pc_secret_hash);
CREATE INDEX IF NOT EXISTS idx_users_mobile_hash ON users(mobile_token_hash);
CREATE INDEX IF NOT EXISTS idx_users_pairing ON users(pairing_code);
CREATE INDEX IF NOT EXISTS idx_jobs_user_status ON jobs(user_id, status, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_proposals_user_updated ON proposals(user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_portfolio_user_niche ON portfolio_items(user_id, niche);
CREATE INDEX IF NOT EXISTS idx_actions_user_pending ON remote_actions(user_id, processed, id ASC);
CREATE INDEX IF NOT EXISTS idx_rejected_user_at ON rejected_jobs(user_id, rejected_at DESC);
