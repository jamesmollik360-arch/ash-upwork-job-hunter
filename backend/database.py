r"""
SQLite persistence layer stored at %APPDATA%\AshUpworkJobHunter\nova_jobs.db.

Tables:
  - jobs: Passing jobs analyzed by Gemini with cover letter, original AI draft, Bangla summary, warnings, status.
  - rejected_jobs: Audit log of both Stage 1 (local $0) and Stage 3 (Gemini AI) rejected jobs.
  - seen_job_ids: Deduplication registry seeded from sent_job_ids.txt on first run.
  - api_usage: Token and estimated USD cost tracking per Gemini API call.
  - portfolio_items: Verified portfolio folders, videos, and YouTube channels (auto-seeded from training docs).
  - portfolio_rules: Learned "Fix & Teach" routing rules (keywords/niche -> portfolio_item_ids).
  - training_examples: User-edited cover letter training pairs (original_ai_draft -> user_final_letter).
  - style_rules: Toggleable writing & style rules injected into Stage 3 Gemini calls.
  - niche_playbooks: Per-niche winning instructions (Documentary, Football, Reels, Talking Head, SaaS, AI Ads).
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from backend.filters import (
    build_apply_url,
    build_details_url,
    classify_job_category,
    exact_job_id,
    format_bd_time,
    match_search_category_aliases,
    normalize_category_label,
)
from backend.paths import get_db_path, get_training_file

BD_TZ = timezone(timedelta(hours=6))
_DB_LOCK = threading.RLock()

# ---------------- Verified Seed Data from NOVA_UPWORK_MASTER_TRAINING.md ----------------

SEED_PORTFOLIO_ITEMS: list[dict[str, Any]] = [
    # Niche Folders
    {"title": "Full Video Editing Portfolio (All Niches)", "niche": "General", "url": "https://drive.google.com/drive/folders/1kQyve8RVqx8rM67IzNZfn7iLuq0Pmo1o", "item_type": "folder", "keywords": "general, all, portfolio, video editing, youtube", "is_ai_video": 0, "notes": "Master portfolio folder covering all niches."},
    {"title": "Ads - Higher Quality (Service + Product Ads)", "niche": "Ads & Commercials", "url": "https://drive.google.com/drive/folders/1IWt0rXIof-VwnzpWXcmOsX5BnsauVdZq", "item_type": "folder", "keywords": "ads, commercial, product ad, service ad, meta ads, ugc ad, facebook ad, paid ads", "is_ai_video": 0, "notes": "High-quality service and product ads."},
    {"title": "Ads & Commercials (All)", "niche": "Ads & Commercials", "url": "https://drive.google.com/drive/folders/11vXEGzl3gr2ASdDLKyTGxupBnJtmgzqB", "item_type": "folder", "keywords": "ads, commercials, promo, promotional, marketing video", "is_ai_video": 0, "notes": "Full ads and commercials folder."},
    {"title": "AI Video Production (AI Jobs ONLY)", "niche": "AI Video", "url": "https://drive.google.com/drive/folders/1BYBTb0EPSmouZdCKYm3INqmwEhxLP16h", "item_type": "folder", "keywords": "ai video, ai commercial, ai ad, veo, higgsfield, heygen, elevenlabs, ai film, generative ai", "is_ai_video": 1, "notes": "STRICT: Send ONLY for AI video jobs. NEVER send for non-AI jobs."},
    {"title": "SaaS, App Promo & Motion Graphics", "niche": "SaaS & Motion Graphics", "url": "https://drive.google.com/drive/folders/1JVAuvSW2qze9hHLNkTqv-XW7WM-SMjkA", "item_type": "folder", "keywords": "saas, app promo, software demo, ui animation, motion graphics, explainer, product launch, tech promo", "is_ai_video": 0, "notes": "SaaS explainers, app promos, and sleek motion graphics."},
    {"title": "Reels / Shorts / TikTok", "niche": "Short-Form", "url": "https://drive.google.com/drive/folders/1VyYnhz9fIlbqFZrftZ5-QhdcIKX8tBgf", "item_type": "folder", "keywords": "reels, shorts, tiktok, vertical, short form, instagram reels, youtube shorts, captions", "is_ai_video": 0, "notes": "Main short-form vertical editing folder."},
    {"title": "Documentary Video Portfolios (Main)", "niche": "Documentary", "url": "https://drive.google.com/drive/folders/1-mk_dCNJ0s5o0lkPTt6ztbK7frLjs4KX", "item_type": "folder", "keywords": "documentary, faceless, storytelling, explainer, youtube documentary, magnatesmedia, vox, true crime, history", "is_ai_video": 0, "notes": "Main YouTube documentary & faceless storytelling folder."},
    {"title": "Talking Head - Long Form", "niche": "Talking Head", "url": "https://drive.google.com/drive/folders/1m1da8OkPhEjesP4vT1cNuGimeb7QRu7F", "item_type": "folder", "keywords": "talking head, vlog, long form, youtube, educational, course, creator, commentary, ali abdaal, iman gadzhi", "is_ai_video": 0, "notes": "Long-form talking head and vlog edits."},
    {"title": "Podcast (Full Episodes, Intros/Trailers, Clips)", "niche": "Podcast", "url": "https://drive.google.com/drive/folders/1cjXvbI7z6uK4MdLXl--3oQqd4bHjIptk", "item_type": "folder", "keywords": "podcast, multicam, interview, episode, podcast clips, podcast trailer, podcast intro", "is_ai_video": 0, "notes": "Full podcast episodes, intros/trailers, and short clips."},
    {"title": "Finance Videos", "niche": "Finance", "url": "https://drive.google.com/drive/folders/10gncjesipPoibLlc8P1qS8a4Lmit4Mqd", "item_type": "folder", "keywords": "finance, investing, crypto, trading, stocks, business, wealth, money, accounting, tax", "is_ai_video": 0, "notes": "Finance and business YouTube edits."},
    {"title": "Sports Videos", "niche": "Sports", "url": "https://drive.google.com/drive/folders/18ygwJIGzC0J3Gi_WiNScSSqjCrrE9p43", "item_type": "folder", "keywords": "sports, nba, nfl, ufc, boxing, cricket, basketball, athlete, highlights, sports documentary", "is_ai_video": 0, "notes": "Sports documentaries and highlight edits."},
    {"title": "Real Estate Videos", "niche": "Real Estate", "url": "https://drive.google.com/drive/folders/1cPV-VP_CyZ3EZ2qhoLtJj_0VSg7lMGfl", "item_type": "folder", "keywords": "real estate, property, realtor, architecture, house tour, walkthrough, luxury home", "is_ai_video": 0, "notes": "Real estate listings, tours, and realtor promos."},
    {"title": "Travel Videos", "niche": "Travel", "url": "https://drive.google.com/drive/folders/1c0ZJq06gcTss_pnxpgM-OUtmGen1drK7", "item_type": "folder", "keywords": "travel, vlog, tourism, adventure, hotel, destination, cinematic travel", "is_ai_video": 0, "notes": "Travel vlogs and destination edits."},
    {"title": "Beauty & Wellness", "niche": "Beauty & Wellness", "url": "https://drive.google.com/drive/folders/1dTFV60ciFfSi_R7i7Vr7rdLBoXCIY_9e", "item_type": "folder", "keywords": "beauty, skincare, cosmetics, wellness, spa, fashion, makeup, aesthetics", "is_ai_video": 0, "notes": "Beauty, skincare, and wellness edits."},
    {"title": "Gym, Fitness, Yoga & Health", "niche": "Fitness & Health", "url": "https://drive.google.com/drive/folders/1l6kCf7wzK8qZm9mf8uiB62dgFkBf2EMG", "item_type": "folder", "keywords": "fitness, gym, workout, yoga, health, nutrition, bodybuilding, coaching, trainer, medical", "is_ai_video": 0, "notes": "Fitness, gym, yoga, and health channels."},
    {"title": "Gaming Videos", "niche": "Gaming", "url": "https://drive.google.com/drive/folders/1drySuVuUO6Ov2Y83NPN4mvXeuCVzfB6U", "item_type": "folder", "keywords": "gaming, esports, minecraft, roblox, fortnite, twitch, gameplay, stream highlights", "is_ai_video": 0, "notes": "Gaming YouTube & stream highlight edits."},
    {"title": "Cooking & Food", "niche": "Cooking", "url": "https://drive.google.com/drive/folders/1q_-pfrOlbcmUnlOe_yDfEr59xinUvzhn", "item_type": "folder", "keywords": "cooking, recipe, food, chef, restaurant, culinary, kitchen", "is_ai_video": 0, "notes": "Cooking, recipe, and restaurant video edits."},
    {"title": "Event Videos (Hype / Show Intro)", "niche": "Events", "url": "https://drive.google.com/drive/folders/1Q0_zWl1gJnY1YTtddAGLg18zboRrqpb0", "item_type": "folder", "keywords": "event, hype reel, conference, sizzle reel, show intro, recap, festival, wedding", "is_ai_video": 0, "notes": "Event recaps, hype reels, and show intros."},
    # Individual Videos & Channels
    {"title": "Zekiel's Football Tales (100+ Football Docs Channel)", "niche": "Football", "url": "https://www.youtube.com/@ZekielsFootballTales", "item_type": "channel", "keywords": "football, soccer, premier league, champions league, football documentary, football storytelling", "is_ai_video": 0, "notes": "100+ football storytelling documentaries edited on this channel."},
    {"title": "Tap-In Football (Football Doc Channel)", "niche": "Football", "url": "https://www.youtube.com/@Tap-InFootball", "item_type": "channel", "keywords": "football, soccer, tap-in football, football documentary", "is_ai_video": 0, "notes": "Football documentary work reference channel."},
    {"title": "Million-View Football Proof Video", "niche": "Football", "url": "https://www.youtube.com/watch?v=XTLsFPC0F88&t=21s", "item_type": "video", "keywords": "football, soccer, viral football, football documentary, million views", "is_ai_video": 0, "notes": "Primary football proof video for Football Template opener."},
    {"title": "Football Documentary Sample (Drive)", "niche": "Football", "url": "https://drive.google.com/file/d/1qfT-6lELOVBww5hE-Nd70up6n-5K746k/view?usp=sharing", "item_type": "video", "keywords": "football, soccer, football documentary, sample", "is_ai_video": 0, "notes": "Direct Drive football documentary sample."},
    {"title": "Wildlife / Prehistoric / Animal Documentary", "niche": "Documentary", "url": "https://drive.google.com/file/d/1l40fjHtnkPGKO8TQqpZC3yPKMcQ35Ew9/view", "item_type": "video", "keywords": "wildlife, animal, nature, prehistoric, dinosaur, ocean, documentary", "is_ai_video": 0, "notes": "Individual sample for wildlife/animal documentaries."},
    {"title": "Athlete Documentary (Hyrox)", "niche": "Sports", "url": "https://drive.google.com/file/d/1puJlxVne6XJ2IsEPsZG-dKTd9MGbo_mx/view", "item_type": "video", "keywords": "athlete, hyrox, running, marathon, fitness documentary, sports documentary", "is_ai_video": 0, "notes": "Individual athlete storytelling documentary sample."},
    {"title": "Factory Tour (Vlog / Doc Sample)", "niche": "Talking Head", "url": "https://drive.google.com/file/d/1iOfEBxRd7IuHAhs85R12hm6HyMJBB6TW/view", "item_type": "video", "keywords": "factory tour, vlog, blog, business tour, behind the scenes, long form", "is_ai_video": 0, "notes": "Individual vlog/documentary factory tour sample."},
    {"title": "F1 / Motorsport Documentary Sample 1", "niche": "Sports", "url": "https://drive.google.com/file/d/1bFPCVtdWPA0kQkpibPR4cC8dLbrzJIWT/view", "item_type": "video", "keywords": "f1, formula 1, motorsport, racing, cars, automotive", "is_ai_video": 0, "notes": "F1 / motorsport documentary sample 1."},
    {"title": "F1 / Motorsport Documentary Sample 2", "niche": "Sports", "url": "https://drive.google.com/file/d/1lfhADgSZdXG8rjJBP0fPBZWCz723-nwh/view", "item_type": "video", "keywords": "f1, formula 1, motorsport, racing, cars, automotive", "is_ai_video": 0, "notes": "F1 / motorsport documentary sample 2."},
    {"title": "History / Military / Geopolitics Sample 1", "niche": "Documentary", "url": "https://drive.google.com/file/d/1nOT4DG41tkG2Xtdk5PNKmagdCo5C4Sgz/view", "item_type": "video", "keywords": "history, military, war, geopolitics, empire, true crime, historical documentary", "is_ai_video": 0, "notes": "History / military / geopolitics documentary sample 1."},
    {"title": "History / Military / Geopolitics Sample 2", "niche": "Documentary", "url": "https://drive.google.com/file/d/1pgjY8khWJGsh4DfiMJJnrjCy4Ylq_f7_/view", "item_type": "video", "keywords": "history, military, war, geopolitics, documentary, maps", "is_ai_video": 0, "notes": "History / military / geopolitics documentary sample 2."},
    {"title": "Science / Space / Mega-Projects Sample 1", "niche": "Documentary", "url": "https://drive.google.com/file/d/1pzzB_r5FH2lymtO5mvImZ6Tkw-9c_WRR/view", "item_type": "video", "keywords": "science, space, engineering, mega projects, tech, nasa, construction", "is_ai_video": 0, "notes": "Science / mega-projects / tech documentary sample 1."},
    {"title": "Science / Space / Mega-Projects Sample 2", "niche": "Documentary", "url": "https://drive.google.com/file/d/1DlVi4dPdeObgAnVrWF0yXFBCi1W2j7ym/view", "item_type": "video", "keywords": "science, space, engineering, mega projects, tech, future", "is_ai_video": 0, "notes": "Science / mega-projects / tech documentary sample 2."},
    {"title": "Science / Space / Mega-Projects Sample 3", "niche": "Documentary", "url": "https://drive.google.com/file/d/1dhuBdo-bTd3AgmG2ghKTyMwBPjymEzox/view", "item_type": "video", "keywords": "science, space, engineering, mega projects, tech", "is_ai_video": 0, "notes": "Science / mega-projects / tech documentary sample 3."},
    {"title": "Short-Form Reels Sample 1", "niche": "Short-Form", "url": "https://drive.google.com/file/d/1c4WDCLvhvTjqUS7Im-2tJNAE5s7x8Q2C/view", "item_type": "video", "keywords": "reels, shorts, tiktok, short form, vertical sample", "is_ai_video": 0, "notes": "Individual short-form Reels sample 1."},
    {"title": "Short-Form Reels Sample 2", "niche": "Short-Form", "url": "https://drive.google.com/file/d/120DyjJ__Ym9A9p2UKGcJjO07VoqNGl_4/view", "item_type": "video", "keywords": "reels, shorts, tiktok, short form, vertical sample", "is_ai_video": 0, "notes": "Individual short-form Reels sample 2."},
    {"title": "Short-Form Reels Sample 3", "niche": "Short-Form", "url": "https://drive.google.com/file/d/1me1ebEng71pD6t84l-7qBMJuXT8IX7n7/view", "item_type": "video", "keywords": "reels, shorts, tiktok, short form, vertical sample", "is_ai_video": 0, "notes": "Individual short-form Reels sample 3."},
]

SEED_STYLE_RULES: list[dict[str, Any]] = [
    {"title": "Zero Em Dashes Anywhere", "category": "formatting", "rule_text": "NEVER use the em dash (—) anywhere in cover letters, screening answers, or summaries. Use plain commas or periods instead.", "source": "default"},
    {"title": "Natural Human Voice (80-130 Words)", "category": "length", "rule_text": "Keep cover letters between 80 and 130 words in warm, direct, conversational Upwork chat style. Avoid textbook perfection.", "source": "default"},
    {"title": "Portfolio Hook in First 2 Lines", "category": "tone", "rule_text": "Skip bio dumps ('I have 5 years of experience, Top Rated...'). Open with a natural hook that directs the client to click the matching portfolio link immediately.", "source": "default"},
    {"title": "No Bullet Lists or Labeled Link Prefixes", "category": "formatting", "rule_text": "Never use bullet points or '- Label: URL' link prefixes inside cover letters. Paste raw links cleanly on their own lines.", "source": "default"},
    {"title": "Forbidden AI Openers & Transitions", "category": "forbidden", "rule_text": "Never start sentences with gerund taglines ('Turning raw footage into...', 'Elevating...') or 'For X,' / 'To make X,', and never use 'However,', 'Furthermore,', 'Additionally,', or 'Moreover,'.", "source": "default"},
    {"title": "Real Tools Only", "category": "wording", "rule_text": "Claim ONLY real tools: Premiere Pro, After Effects, DaVinci Resolve, CapCut Pro, Blender, Photoshop, Illustrator, Higgsfield, Google Veo, HeyGen, ElevenLabs. NEVER mention Runway, Kling, Suno, or Synthesia.", "source": "default"},
    {"title": "Never Send AI Links for Non-AI Jobs", "category": "forbidden", "rule_text": "Strictly forbid sending AI Video Production portfolio links on standard non-AI video editing jobs.", "source": "default"},
    {"title": "Pricing Boundaries", "category": "pricing", "rule_text": "Standard hourly is $30/hr. Minimal short-form $20-$35, advanced/motion short-form $50-$80, talking-head long-form $6-$25/min, SaaS promos $400-$600, AI ads $80+. Ask for reference video & client budget when scope is unclear.", "source": "default"},
]

SEED_NICHE_PLAYBOOKS: list[dict[str, Any]] = [
    {"niche": "Documentary", "title": "Documentary & Faceless Storytelling", "keywords": "documentary, faceless, history, science, true crime, military, geopolitics, magnatesmedia, vox, explainer", "instructions": "Open with matching niche individual sample links (if count asked) or Documentary folder. Ask average video duration, videos per week/month, and budget per video. Offer a free 30-second to 1-minute sample from their script & voiceover ONLY AFTER price is finalized."},
    {"niche": "Football", "title": "Football / Soccer Documentary Template", "keywords": "football, soccer, premier league, champions league, tap-in, zekiel, messi, ronaldo", "instructions": "Use mandatory Football proof template: highlight million-view proof (https://www.youtube.com/watch?v=XTLsFPC0F88&t=21s), Tap-In Football + Drive sample, and 100+ docs on ZekielsFootballTales. Mention Zekiel's rate ($50 per 8-12 min) and ask their per-video rate for their duration. Capacity 12-15 videos/month. Sample only after price agreement."},
    {"niche": "Short-Form", "title": "Reels, Shorts & TikTok", "keywords": "reels, shorts, tiktok, vertical, short form, instagram, captions, hormozi", "instructions": "Lead with Reels/Shorts folder or 1-3 short-form Drive samples. Quote $20-$35 for minimal edits or $50-$80 for motion-graphics/advanced edits (24-48h turnaround per video, 3-4 days for 5-10 batch). Never offer free unpaid tests."},
    {"niche": "Talking Head", "title": "Talking Head & Vlog Long-Form", "keywords": "talking head, vlog, blog, commentary, educational, youtube long form, ali abdaal, course", "instructions": "Open with Talking Head Long Form folder + Factory Tour video. Ask whether footage is their own recorded talking-head/vlog or faceless, plus duration and reference video. Quote $6-$25 per finished minute depending on reference complexity."},
    {"niche": "SaaS & Motion Graphics", "title": "SaaS, App Promo & Motion Graphics", "keywords": "saas, app promo, ui animation, software, explainer, product launch, motion graphics", "instructions": "Lead with SaaS, App Promo & Motion Graphics folder. Emphasize clean After Effects UI animation and Premiere pacing. Typical pricing $400-$600 for promos or $50-$80 for short-form motion graphics; ask for script/reference before locking fixed rate."},
    {"niche": "AI Video", "title": "AI Commercials & Generative Video Ads", "keywords": "ai video, ai ad, ai commercial, veo, higgsfield, heygen, elevenlabs, generative", "instructions": "Use AI Video Production folder ONLY when the client explicitly wants AI video. Mention Higgsfield, Google Veo, HeyGen, ElevenLabs + Premiere Pro/After Effects. NEVER claim Runway, Kling, Suno, or Synthesia. Pricing starts at $80+ per AI ad."},
]


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(get_db_path()), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> int:
    """Create tables if needed, migrate columns, and seed sent_job_ids + Portfolio + Training Center."""
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    apply_url TEXT NOT NULL,
                    details_url TEXT NOT NULL,
                    posted_at_utc TEXT,
                    posted_time_bd TEXT,
                    country TEXT DEFAULT 'Unknown',
                    state TEXT DEFAULT '',
                    budget_text TEXT DEFAULT '',
                    budget_type TEXT DEFAULT '',
                    experience_level TEXT DEFAULT '',
                    duration TEXT DEFAULT '',
                    proposals TEXT DEFAULT '',
                    invites_sent TEXT DEFAULT '',
                    interviewing TEXT DEFAULT '',
                    connects_required INTEGER,
                    client_name TEXT DEFAULT '',
                    client_hire_rate INTEGER,
                    client_jobs_posted INTEGER,
                    client_total_hires INTEGER,
                    client_total_spent REAL,
                    client_total_spent_text TEXT DEFAULT '',
                    client_rating REAL,
                    client_review_count INTEGER DEFAULT 0,
                    client_open_jobs INTEGER DEFAULT 0,
                    client_payment_verified INTEGER,
                    description TEXT DEFAULT '',
                    screening_questions_json TEXT DEFAULT '[]',
                    local_warnings_json TEXT DEFAULT '[]',
                    ai_warnings_json TEXT DEFAULT '[]',
                    bangla_summary_json TEXT DEFAULT '[]',
                    portfolio_note TEXT DEFAULT '',
                    cover_letter TEXT DEFAULT '',
                    original_cover_letter TEXT DEFAULT '',
                    skills_json TEXT DEFAULT '[]',
                    attachments_json TEXT DEFAULT '[]',
                    niche TEXT DEFAULT '',
                    category TEXT DEFAULT '',
                    screening_answers_json TEXT DEFAULT '[]',
                    status TEXT DEFAULT 'new',
                    source TEXT DEFAULT 'mcp',
                    is_rescued INTEGER NOT NULL DEFAULT 0,
                    raw_payload_json TEXT DEFAULT '{}',
                    gemini_model TEXT DEFAULT '',
                    prompt_tokens INTEGER DEFAULT 0,
                    output_tokens INTEGER DEFAULT 0,
                    cached_tokens INTEGER DEFAULT 0,
                    estimated_cost_usd REAL DEFAULT 0.0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS rejected_jobs (
                    job_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    details_url TEXT NOT NULL,
                    country TEXT DEFAULT 'Unknown',
                    budget_text TEXT DEFAULT '',
                    posted_time_bd TEXT DEFAULT '',
                    stage TEXT NOT NULL,
                    reject_reason TEXT NOT NULL,
                    raw_payload_json TEXT DEFAULT '{}',
                    rejected_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS seen_job_ids (
                    job_id TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    seen_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS api_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT,
                    operation TEXT NOT NULL,
                    model TEXT NOT NULL,
                    prompt_tokens INTEGER DEFAULT 0,
                    output_tokens INTEGER DEFAULT 0,
                    cached_tokens INTEGER DEFAULT 0,
                    cost_usd REAL DEFAULT 0.0,
                    created_at_utc TEXT NOT NULL,
                    bd_date TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS portfolio_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    niche TEXT NOT NULL DEFAULT 'General',
                    url TEXT NOT NULL UNIQUE,
                    item_type TEXT NOT NULL DEFAULT 'folder',
                    keywords TEXT DEFAULT '',
                    is_ai_video INTEGER NOT NULL DEFAULT 0,
                    notes TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS portfolio_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    niche TEXT NOT NULL DEFAULT '',
                    keywords TEXT NOT NULL DEFAULT '',
                    portfolio_item_ids_json TEXT NOT NULL DEFAULT '[]',
                    note TEXT DEFAULT '',
                    enabled INTEGER NOT NULL DEFAULT 1,
                    hit_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS training_examples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT DEFAULT '',
                    job_title TEXT NOT NULL,
                    niche TEXT DEFAULT '',
                    job_keywords TEXT DEFAULT '',
                    original_ai_draft TEXT NOT NULL,
                    user_final_letter TEXT NOT NULL,
                    portfolio_used TEXT DEFAULT '',
                    change_summary TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS style_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'tone',
                    rule_text TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    source TEXT NOT NULL DEFAULT 'user',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS niche_playbooks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    niche TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    keywords TEXT DEFAULT '',
                    instructions TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS proposals (
                    proposal_id TEXT PRIMARY KEY,
                    job_id TEXT DEFAULT '',
                    job_title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'sent',
                    client_viewed INTEGER DEFAULT NULL,
                    last_message_at TEXT DEFAULT '',
                    cover_letter_sent TEXT DEFAULT '',
                    portfolio_used TEXT DEFAULT '',
                    client_name TEXT DEFAULT '',
                    budget_or_rate TEXT DEFAULT '',
                    source TEXT DEFAULT 'mcp',
                    raw_payload_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS hired_jobs (
                    contract_id TEXT PRIMARY KEY,
                    job_id TEXT DEFAULT '',
                    job_title TEXT NOT NULL,
                    niche TEXT DEFAULT '',
                    keywords TEXT DEFAULT '',
                    client_name TEXT DEFAULT '',
                    client_country TEXT DEFAULT '',
                    budget_or_rate TEXT DEFAULT '',
                    cover_letter_sent TEXT DEFAULT '',
                    portfolio_links_used TEXT DEFAULT '',
                    hired_at TEXT DEFAULT '',
                    source TEXT DEFAULT 'mcp',
                    raw_payload_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS past_work_links (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL UNIQUE,
                    platform TEXT DEFAULT 'drive',
                    title TEXT DEFAULT '',
                    job_title TEXT DEFAULT '',
                    client_name TEXT DEFAULT '',
                    niche TEXT DEFAULT '',
                    keywords TEXT DEFAULT '',
                    context_snippet TEXT DEFAULT '',
                    room_id TEXT DEFAULT '',
                    shared_at TEXT DEFAULT '',
                    is_ai_video INTEGER NOT NULL DEFAULT 0,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS voice_snippets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snippet_hash TEXT NOT NULL UNIQUE,
                    text TEXT NOT NULL,
                    niche TEXT DEFAULT '',
                    source_context TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS cover_letter_chats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    message TEXT NOT NULL,
                    proposed_letter TEXT DEFAULT '',
                    applied INTEGER NOT NULL DEFAULT 0,
                    learned_rule_ids_json TEXT DEFAULT '[]',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_learned_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    niche TEXT NOT NULL DEFAULT 'global',
                    rule_text TEXT NOT NULL,
                    source_job_id TEXT DEFAULT '',
                    source_instruction TEXT DEFAULT '',
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON jobs(status, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_rejected_at ON rejected_jobs(rejected_at DESC);
                CREATE INDEX IF NOT EXISTS idx_usage_bd_date ON api_usage(bd_date);
                CREATE INDEX IF NOT EXISTS idx_portfolio_niche ON portfolio_items(niche);
                CREATE INDEX IF NOT EXISTS idx_proposals_status ON proposals(status, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_hired_at ON hired_jobs(hired_at DESC);
                CREATE INDEX IF NOT EXISTS idx_past_work_niche ON past_work_links(niche);
                CREATE INDEX IF NOT EXISTS idx_chat_job_id ON cover_letter_chats(job_id, id ASC);
                CREATE INDEX IF NOT EXISTS idx_chat_rules_enabled ON chat_learned_rules(enabled, niche);
                """
            )
            _migrate_jobs_columns(conn)
            conn.commit()
            seeded = _seed_sent_job_ids(conn)
            _seed_portfolio_items(conn)
            _seed_style_rules(conn)
            _seed_niche_playbooks(conn)
            return seeded
        finally:
            conn.close()


def _migrate_jobs_columns(conn: sqlite3.Connection) -> None:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
    if "original_cover_letter" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN original_cover_letter TEXT DEFAULT ''")
        conn.execute("UPDATE jobs SET original_cover_letter = cover_letter WHERE original_cover_letter = ''")
    if "skills_json" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN skills_json TEXT DEFAULT '[]'")
    if "attachments_json" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN attachments_json TEXT DEFAULT '[]'")
    if "niche" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN niche TEXT DEFAULT ''")
    if "is_rescued" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN is_rescued INTEGER NOT NULL DEFAULT 0")
    if "category" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN category TEXT DEFAULT ''")

    # Lightweight one-time backfill for unlabeled existing jobs (Documentary / SaaS Video only)
    unlabeled = conn.execute(
        "SELECT job_id, title, description, niche, skills_json FROM jobs WHERE COALESCE(category, '') = ''"
    ).fetchall()
    for r in unlabeled:
        cat = classify_job_category(dict(r))
        if cat:
            conn.execute("UPDATE jobs SET category = ? WHERE job_id = ?", (cat, r["job_id"]))


def _seed_sent_job_ids(conn: sqlite3.Connection) -> int:
    sent_file = get_training_file("sent_job_ids.txt")
    if not sent_file.exists():
        return 0
    now_iso = datetime.now(timezone.utc).isoformat()
    count = 0
    try:
        lines = sent_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        rows = []
        for line in lines:
            raw_id = line.strip()
            if not raw_id or raw_id.startswith("#"):
                continue
            cleaned = normalize_id_for_lookup(raw_id)
            if cleaned:
                rows.append((cleaned, "legacy_sent_job_ids", now_iso))
        if rows:
            cur = conn.executemany(
                "INSERT OR IGNORE INTO seen_job_ids (job_id, source, seen_at) VALUES (?, ?, ?)",
                rows,
            )
            conn.commit()
            count = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
    except Exception:
        pass
    return count


def _seed_portfolio_items(conn: sqlite3.Connection) -> None:
    existing_count = conn.execute("SELECT COUNT(*) FROM portfolio_items").fetchone()[0]
    if existing_count > 0:
        return
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.executemany(
        """
        INSERT OR IGNORE INTO portfolio_items
            (title, niche, url, item_type, keywords, is_ai_video, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                item["title"],
                item["niche"],
                item["url"],
                item["item_type"],
                item["keywords"],
                int(item["is_ai_video"]),
                item["notes"],
                now_iso,
                now_iso,
            )
            for item in SEED_PORTFOLIO_ITEMS
        ],
    )
    conn.commit()


def _seed_style_rules(conn: sqlite3.Connection) -> None:
    existing_count = conn.execute("SELECT COUNT(*) FROM style_rules").fetchone()[0]
    if existing_count > 0:
        return
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.executemany(
        """
        INSERT INTO style_rules (title, category, rule_text, enabled, source, created_at, updated_at)
        VALUES (?, ?, ?, 1, ?, ?, ?)
        """,
        [
            (r["title"], r["category"], r["rule_text"], r["source"], now_iso, now_iso)
            for r in SEED_STYLE_RULES
        ],
    )
    conn.commit()


def _seed_niche_playbooks(conn: sqlite3.Connection) -> None:
    existing_count = conn.execute("SELECT COUNT(*) FROM niche_playbooks").fetchone()[0]
    if existing_count > 0:
        return
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.executemany(
        """
        INSERT OR IGNORE INTO niche_playbooks (niche, title, keywords, instructions, enabled, updated_at)
        VALUES (?, ?, ?, ?, 1, ?)
        """,
        [
            (p["niche"], p["title"], p["keywords"], p["instructions"], now_iso)
            for p in SEED_NICHE_PLAYBOOKS
        ],
    )
    conn.commit()


def normalize_id_for_lookup(job_id: str) -> str:
    return exact_job_id(job_id)


def is_job_seen(job_id: str) -> bool:
    norm = normalize_id_for_lookup(job_id)
    candidates = (job_id, norm, f"~02{norm}")
    with _DB_LOCK:
        conn = _connect()
        try:
            for table in ("jobs", "rejected_jobs", "seen_job_ids"):
                row = conn.execute(
                    f"SELECT 1 FROM {table} WHERE job_id IN (?, ?, ?) LIMIT 1",
                    candidates,
                ).fetchone()
                if row:
                    return True
            return False
        finally:
            conn.close()


def mark_job_seen(job_id: str, source: str = "scan") -> None:
    norm = normalize_id_for_lookup(job_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                "INSERT OR IGNORE INTO seen_job_ids (job_id, source, seen_at) VALUES (?, ?, ?)",
                (norm, source, now_iso),
            )
            conn.commit()
        finally:
            conn.close()


def save_passing_job(job_data: dict[str, Any]) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    job_id = normalize_id_for_lookup(job_data["job_id"])
    cover_letter = job_data.get("cover_letter", "")
    original_cover_letter = job_data.get("original_cover_letter") or cover_letter
    skills = job_data.get("skills") or []
    attachments = job_data.get("attachments") or []

    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO jobs (
                    job_id, title, apply_url, details_url, posted_at_utc, posted_time_bd,
                    country, state, budget_text, budget_type, experience_level, duration,
                    proposals, invites_sent, interviewing, connects_required,
                    client_name, client_hire_rate, client_jobs_posted, client_total_hires,
                    client_total_spent, client_total_spent_text, client_rating,
                    client_review_count, client_open_jobs, client_payment_verified,
                    description, screening_questions_json, local_warnings_json,
                    ai_warnings_json, bangla_summary_json, portfolio_note,
                    cover_letter, original_cover_letter, skills_json, attachments_json, niche, category,
                    screening_answers_json, status, source, is_rescued,
                    raw_payload_json, gemini_model, prompt_tokens, output_tokens,
                    cached_tokens, estimated_cost_usd, created_at, updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                ON CONFLICT(job_id) DO UPDATE SET
                    title = CASE WHEN excluded.title != '' THEN excluded.title ELSE jobs.title END,
                    posted_at_utc = CASE WHEN excluded.posted_at_utc != '' THEN excluded.posted_at_utc ELSE jobs.posted_at_utc END,
                    posted_time_bd = CASE WHEN excluded.posted_time_bd != '' THEN excluded.posted_time_bd ELSE jobs.posted_time_bd END,
                    proposals = CASE WHEN excluded.proposals != '' THEN excluded.proposals ELSE jobs.proposals END,
                    description = CASE WHEN LENGTH(excluded.description) >= LENGTH(jobs.description) THEN excluded.description ELSE jobs.description END,
                    local_warnings_json=excluded.local_warnings_json,
                    ai_warnings_json=excluded.ai_warnings_json,
                    bangla_summary_json=excluded.bangla_summary_json,
                    portfolio_note=excluded.portfolio_note,
                    cover_letter=excluded.cover_letter,
                    original_cover_letter=excluded.original_cover_letter,
                    skills_json=excluded.skills_json,
                    attachments_json=excluded.attachments_json,
                    niche=excluded.niche,
                    category = CASE WHEN excluded.category != '' THEN excluded.category ELSE jobs.category END,
                    screening_answers_json=excluded.screening_answers_json,
                    status=excluded.status,
                    source=excluded.source,
                    is_rescued=excluded.is_rescued,
                    gemini_model=excluded.gemini_model,
                    prompt_tokens=excluded.prompt_tokens,
                    output_tokens=excluded.output_tokens,
                    cached_tokens=excluded.cached_tokens,
                    estimated_cost_usd=excluded.estimated_cost_usd,
                    updated_at=excluded.updated_at
                """,
                (
                    job_id,
                    job_data.get("title", ""),
                    build_apply_url(job_id),
                    build_details_url(job_id),
                    job_data.get("posted_at_utc", ""),
                    job_data.get("posted_time_bd", ""),
                    job_data.get("country", "Unknown"),
                    job_data.get("state", ""),
                    job_data.get("budget_text", ""),
                    job_data.get("budget_type", ""),
                    job_data.get("experience_level", ""),
                    job_data.get("duration", ""),
                    str(job_data.get("proposals", "")),
                    str(job_data.get("invites_sent", "")),
                    str(job_data.get("interviewing", "")),
                    job_data.get("connects_required"),
                    job_data.get("client_name", ""),
                    job_data.get("client_hire_rate"),
                    job_data.get("client_jobs_posted"),
                    job_data.get("client_total_hires"),
                    job_data.get("client_total_spent"),
                    job_data.get("client_total_spent_text", ""),
                    job_data.get("client_rating"),
                    job_data.get("client_review_count", 0),
                    job_data.get("client_open_jobs", 0),
                    1 if job_data.get("client_payment_verified") is True else (0 if job_data.get("client_payment_verified") is False else None),
                    job_data.get("description", ""),
                    json.dumps(job_data.get("screening_questions", []), ensure_ascii=False),
                    json.dumps(job_data.get("local_warnings", []), ensure_ascii=False),
                    json.dumps(job_data.get("ai_warnings", []), ensure_ascii=False),
                    json.dumps(job_data.get("bangla_summary_bullets", []), ensure_ascii=False),
                    job_data.get("portfolio_note", ""),
                    cover_letter,
                    original_cover_letter,
                    json.dumps(skills, ensure_ascii=False),
                    json.dumps(attachments, ensure_ascii=False),
                    job_data.get("niche", ""),
                    normalize_category_label(job_data.get("category", "")) or classify_job_category(job_data),
                    json.dumps(job_data.get("screening_answers", []), ensure_ascii=False),
                    job_data.get("status", "new"),
                    job_data.get("source", "mcp"),
                    1 if job_data.get("is_rescued") else 0,
                    json.dumps(job_data.get("raw_payload", {}), ensure_ascii=False),
                    job_data.get("gemini_model", ""),
                    int(job_data.get("prompt_tokens", 0) or 0),
                    int(job_data.get("output_tokens", 0) or 0),
                    int(job_data.get("cached_tokens", 0) or 0),
                    float(job_data.get("estimated_cost_usd", 0.0) or 0.0),
                    now_iso,
                    now_iso,
                ),
            )
            conn.execute(
                "INSERT OR IGNORE INTO seen_job_ids (job_id, source, seen_at) VALUES (?, ?, ?)",
                (job_id, "passing", now_iso),
            )
            conn.commit()
            return get_job_by_id(job_id) or {}
        finally:
            conn.close()


def save_rejected_job(
    job_id: str,
    title: str,
    details_url: str,
    country: str,
    budget_text: str,
    posted_time_bd: str,
    stage: str,
    reject_reason: str,
    raw_payload: Optional[dict[str, Any]] = None,
) -> None:
    norm_id = normalize_id_for_lookup(job_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO rejected_jobs (
                    job_id, title, details_url, country, budget_text,
                    posted_time_bd, stage, reject_reason, raw_payload_json, rejected_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    norm_id,
                    title or "Untitled",
                    build_details_url(norm_id) if norm_id else details_url,
                    country or "Unknown",
                    budget_text or "",
                    posted_time_bd or "",
                    stage,
                    reject_reason,
                    json.dumps(raw_payload or {}, ensure_ascii=False),
                    now_iso,
                ),
            )
            conn.execute(
                "INSERT OR IGNORE INTO seen_job_ids (job_id, source, seen_at) VALUES (?, ?, ?)",
                (norm_id, stage, now_iso),
            )
            conn.commit()
        finally:
            conn.close()


def record_api_usage(
    job_id: Optional[str],
    operation: str,
    model: str,
    prompt_tokens: int,
    output_tokens: int,
    cached_tokens: int,
    cost_usd: float,
) -> None:
    now_utc = datetime.now(timezone.utc)
    bd_date = now_utc.astimezone(BD_TZ).strftime("%Y-%m-%d")
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO api_usage (
                    job_id, operation, model, prompt_tokens, output_tokens,
                    cached_tokens, cost_usd, created_at_utc, bd_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    operation,
                    model,
                    int(prompt_tokens or 0),
                    int(output_tokens or 0),
                    int(cached_tokens or 0),
                    float(cost_usd or 0.0),
                    now_utc.isoformat(),
                    bd_date,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def _safe_json_loads(text: str, default: Any) -> Any:
    try:
        return json.loads(text) if text else default
    except Exception:
        return default


def _dedup_preserve(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        s = str(item).strip()
        if not s:
            continue
        key = s.lower()
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out


def _row_to_job(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    clean_id = exact_job_id(d.get("job_id") or d.get("apply_url") or d.get("details_url"))
    if clean_id:
        d["job_id"] = clean_id
        d["apply_url"] = build_apply_url(clean_id)
        d["details_url"] = build_details_url(clean_id)
    d["screening_questions"] = _safe_json_loads(d.pop("screening_questions_json", "[]"), [])
    d["local_warnings"] = _safe_json_loads(d.pop("local_warnings_json", "[]"), [])
    d["ai_warnings"] = _safe_json_loads(d.pop("ai_warnings_json", "[]"), [])
    d["all_warnings"] = _dedup_preserve(d["local_warnings"] + d["ai_warnings"])
    d["bangla_summary_bullets"] = _safe_json_loads(d.pop("bangla_summary_json", "[]"), [])
    d["screening_answers"] = _safe_json_loads(d.pop("screening_answers_json", "[]"), [])
    d["skills"] = _safe_json_loads(d.pop("skills_json", "[]"), [])
    d["attachments"] = _safe_json_loads(d.pop("attachments_json", "[]"), [])
    d["raw_payload"] = _safe_json_loads(d.pop("raw_payload_json", "{}"), {})
    if not d.get("original_cover_letter"):
        d["original_cover_letter"] = d.get("cover_letter", "")
    pv = d.get("client_payment_verified")
    d["client_payment_verified"] = None if pv is None else bool(pv)
    d["is_rescued"] = bool(d.get("is_rescued"))
    d["category"] = normalize_category_label(d.get("category") or "")
    # Always display full Date + Time (BD) from canonical ISO timestamp
    iso_src = d.get("posted_at_utc") or d.get("created_at") or ""
    if iso_src and "T" in str(iso_src):
        _, bd_full = format_bd_time(iso_src)
        d["posted_time_bd"] = bd_full
    return d


def get_job_by_id(job_id: str) -> Optional[dict[str, Any]]:
    norm = normalize_id_for_lookup(job_id)
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (norm,)).fetchone()
            return _row_to_job(row) if row else None
        finally:
            conn.close()


def list_jobs(
    status_filter: Optional[str] = None,
    search: str = "",
    category: str = "",
    limit: int = 200,
) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            where = []
            params: list[Any] = []
            if status_filter == "feed":
                where.append("status = 'new'")
            elif status_filter == "saved_applied":
                where.append("status IN ('applied', 'saved')")
            elif status_filter and status_filter != "all":
                where.append("status = ?")
                params.append(status_filter)

            cat_norm = normalize_category_label(category)
            if cat_norm:
                where.append("category = ?")
                params.append(cat_norm)

            if search.strip():
                q = f"%{search.strip()}%"
                search_parts = [
                    "title LIKE ?",
                    "country LIKE ?",
                    "description LIKE ?",
                    "cover_letter LIKE ?",
                    "skills_json LIKE ?",
                    "category LIKE ?",
                ]
                params.extend([q, q, q, q, q, q])
                alias_cats = sorted(match_search_category_aliases(search))
                if alias_cats:
                    placeholders = ", ".join("?" for _ in alias_cats)
                    search_parts.append(f"category IN ({placeholders})")
                    params.extend(alias_cats)
                where.append(f"({' OR '.join(search_parts)})")

            clause = f"WHERE {' AND '.join(where)}" if where else ""
            params.append(limit)
            rows = conn.execute(
                f"SELECT * FROM jobs {clause} "
                f"ORDER BY CASE WHEN posted_at_utc LIKE '____-__-__T%' THEN posted_at_utc ELSE created_at END DESC, "
                f"created_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [_row_to_job(r) for r in rows]
        finally:
            conn.close()


def get_job_category_counts(status_filter: Optional[str] = None) -> dict[str, int]:
    """Return exact counts for All / Documentary / SaaS Video within the requested tab."""
    with _DB_LOCK:
        conn = _connect()
        try:
            where = ""
            params: list[Any] = []
            if status_filter == "feed":
                where = "WHERE status = 'new'"
            elif status_filter == "saved_applied":
                where = "WHERE status IN ('applied', 'saved')"
            elif status_filter and status_filter != "all":
                where = "WHERE status = ?"
                params.append(status_filter)
            rows = conn.execute(
                f"SELECT COALESCE(category, '') AS cat, COUNT(*) AS cnt FROM jobs {where} GROUP BY COALESCE(category, '')",
                params,
            ).fetchall()
            counts = {"all": 0, "Documentary": 0, "SaaS Video": 0}
            for r in rows:
                c_val = int(r["cnt"] or 0)
                counts["all"] += c_val
                norm = normalize_category_label(r["cat"])
                if norm in counts:
                    counts[norm] += c_val
            return counts
        finally:
            conn.close()


def update_job_description(job_id: str, description: str) -> Optional[dict[str, Any]]:
    """Safely replace a truncated job description with the full untruncated text."""
    norm = normalize_id_for_lookup(job_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                "UPDATE jobs SET description = ?, updated_at = ? WHERE job_id = ?",
                (str(description or ""), now_iso, norm),
            )
            conn.commit()
            return get_job_by_id(norm)
        finally:
            conn.close()


def update_job_status(job_id: str, status: str) -> Optional[dict[str, Any]]:
    norm = normalize_id_for_lookup(job_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                "UPDATE jobs SET status = ?, updated_at = ? WHERE job_id = ?",
                (status, now_iso, norm),
            )
            conn.commit()
            return get_job_by_id(norm)
        finally:
            conn.close()


def update_job_content(
    job_id: str,
    cover_letter: Optional[str] = None,
    original_cover_letter: Optional[str] = None,
    screening_answers: Optional[list[str]] = None,
    bangla_summary_bullets: Optional[list[str]] = None,
    portfolio_note: Optional[str] = None,
    ai_warnings: Optional[list[str]] = None,
    gemini_model: Optional[str] = None,
    prompt_tokens: Optional[int] = None,
    output_tokens: Optional[int] = None,
    cached_tokens: Optional[int] = None,
    estimated_cost_usd: Optional[float] = None,
) -> Optional[dict[str, Any]]:
    norm = normalize_id_for_lookup(job_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    updates = ["updated_at = ?"]
    params: list[Any] = [now_iso]

    if cover_letter is not None:
        updates.append("cover_letter = ?")
        params.append(cover_letter)
    if original_cover_letter is not None:
        updates.append("original_cover_letter = ?")
        params.append(original_cover_letter)
    if screening_answers is not None:
        updates.append("screening_answers_json = ?")
        params.append(json.dumps(screening_answers, ensure_ascii=False))
    if bangla_summary_bullets is not None:
        updates.append("bangla_summary_json = ?")
        params.append(json.dumps(bangla_summary_bullets, ensure_ascii=False))
    if portfolio_note is not None:
        updates.append("portfolio_note = ?")
        params.append(portfolio_note)
    if ai_warnings is not None:
        updates.append("ai_warnings_json = ?")
        params.append(json.dumps(ai_warnings, ensure_ascii=False))
    if gemini_model is not None:
        updates.append("gemini_model = ?")
        params.append(gemini_model)
    if prompt_tokens is not None:
        updates.append("prompt_tokens = prompt_tokens + ?")
        params.append(int(prompt_tokens))
    if output_tokens is not None:
        updates.append("output_tokens = output_tokens + ?")
        params.append(int(output_tokens))
    if cached_tokens is not None:
        updates.append("cached_tokens = cached_tokens + ?")
        params.append(int(cached_tokens))
    if estimated_cost_usd is not None:
        updates.append("estimated_cost_usd = estimated_cost_usd + ?")
        params.append(float(estimated_cost_usd))

    params.append(norm)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(f"UPDATE jobs SET {', '.join(updates)} WHERE job_id = ?", params)
            conn.commit()
            return get_job_by_id(norm)
        finally:
            conn.close()


def list_rejected_jobs(stage: str = "all", search: str = "", limit: int = 300) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            where = []
            params: list[Any] = []
            if stage and stage != "all":
                where.append("stage = ?")
                params.append(stage)
            if search.strip():
                q = f"%{search.strip()}%"
                where.append("(title LIKE ? OR country LIKE ? OR reject_reason LIKE ? OR job_id LIKE ?)")
                params.extend([q, q, q, q])
            clause = f"WHERE {' AND '.join(where)}" if where else ""
            params.append(limit)
            rows = conn.execute(
                f"SELECT job_id, title, details_url, country, budget_text, posted_time_bd, stage, reject_reason, rejected_at "
                f"FROM rejected_jobs {clause} ORDER BY rejected_at DESC LIMIT ?",
                params,
            ).fetchall()
            out = []
            for r in rows:
                item = dict(r)
                clean_id = exact_job_id(item.get("job_id") or item.get("details_url"))
                if clean_id:
                    item["job_id"] = clean_id
                    item["apply_url"] = build_apply_url(clean_id)
                    item["details_url"] = build_details_url(clean_id)
                else:
                    item["apply_url"] = item.get("details_url") or ""
                raw_pbd = str(item.get("posted_time_bd") or "").strip()
                # Upgrade time-only legacy strings to full Date + Time (BD)
                if item.get("rejected_at") and (not raw_pbd or "," not in raw_pbd):
                    _, bd_full = format_bd_time(item["rejected_at"])
                    item["posted_time_bd"] = bd_full
                out.append(item)
            return out
        finally:
            conn.close()


def get_rejected_job_by_id(job_id: str) -> Optional[dict[str, Any]]:
    norm = normalize_id_for_lookup(job_id)
    candidates = (job_id, norm, f"~02{norm}")
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM rejected_jobs WHERE job_id IN (?, ?, ?) LIMIT 1",
                candidates,
            ).fetchone()
            if not row:
                return None
            item = dict(row)
            clean_id = exact_job_id(item.get("job_id") or item.get("details_url"))
            if clean_id:
                item["job_id"] = clean_id
                item["apply_url"] = build_apply_url(clean_id)
                item["details_url"] = build_details_url(clean_id)
            item["raw_payload"] = _safe_json_loads(item.pop("raw_payload_json", "{}"), {})
            return item
        finally:
            conn.close()


def delete_rejected_job(job_id: str) -> bool:
    norm = normalize_id_for_lookup(job_id)
    candidates = (job_id, norm, f"~02{norm}")
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                "DELETE FROM rejected_jobs WHERE job_id IN (?, ?, ?)",
                candidates,
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def get_usage_summary() -> dict[str, Any]:
    today_bd = datetime.now(timezone.utc).astimezone(BD_TZ).strftime("%Y-%m-%d")
    with _DB_LOCK:
        conn = _connect()
        try:
            today = conn.execute(
                """
                SELECT COUNT(*) as calls,
                       COALESCE(SUM(prompt_tokens), 0) as prompt_tokens,
                       COALESCE(SUM(output_tokens), 0) as output_tokens,
                       COALESCE(SUM(cached_tokens), 0) as cached_tokens,
                       COALESCE(SUM(cost_usd), 0.0) as cost_usd
                FROM api_usage WHERE bd_date = ?
                """,
                (today_bd,),
            ).fetchone()
            total = conn.execute(
                "SELECT COUNT(*) as calls, COALESCE(SUM(cost_usd), 0.0) as cost_usd FROM api_usage"
            ).fetchone()
            counts = {
                "feed": conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'new'").fetchone()[0],
                "saved_applied": conn.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('applied', 'saved')").fetchone()[0],
                "rejected_local": conn.execute("SELECT COUNT(*) FROM rejected_jobs WHERE stage = 'local_stage1'").fetchone()[0],
                "rejected_ai": conn.execute("SELECT COUNT(*) FROM rejected_jobs WHERE stage = 'gemini_stage3'").fetchone()[0],
                "seen_total": conn.execute("SELECT COUNT(*) FROM seen_job_ids").fetchone()[0],
                "portfolio_items": conn.execute("SELECT COUNT(*) FROM portfolio_items").fetchone()[0],
                "portfolio_rules": conn.execute("SELECT COUNT(*) FROM portfolio_rules WHERE enabled = 1").fetchone()[0],
                "training_examples": conn.execute("SELECT COUNT(*) FROM training_examples").fetchone()[0],
                "style_rules": conn.execute("SELECT COUNT(*) FROM style_rules WHERE enabled = 1").fetchone()[0],
                "proposals": conn.execute("SELECT COUNT(*) FROM proposals").fetchone()[0],
                "proposals_active": conn.execute("SELECT COUNT(*) FROM proposals WHERE status IN ('sent', 'viewed', 'message_received')").fetchone()[0],
                "hired_jobs": conn.execute("SELECT COUNT(*) FROM hired_jobs").fetchone()[0],
                "past_work_links": conn.execute("SELECT COUNT(*) FROM past_work_links WHERE enabled = 1").fetchone()[0],
                "voice_snippets": conn.execute("SELECT COUNT(*) FROM voice_snippets").fetchone()[0],
                "chat_learned_rules": conn.execute("SELECT COUNT(*) FROM chat_learned_rules WHERE enabled = 1").fetchone()[0],
            }
            return {
                "bd_date": today_bd,
                "today_calls": int(today["calls"]),
                "today_prompt_tokens": int(today["prompt_tokens"]),
                "today_output_tokens": int(today["output_tokens"]),
                "today_cached_tokens": int(today["cached_tokens"]),
                "today_cost_usd": round(float(today["cost_usd"]), 6),
                "total_calls": int(total["calls"]),
                "total_cost_usd": round(float(total["cost_usd"]), 6),
                "counts": counts,
            }
        finally:
            conn.close()


# ---------------- Portfolio Items CRUD ----------------

def _row_to_portfolio_item(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["is_ai_video"] = bool(d.get("is_ai_video"))
    return d


def list_portfolio_items(niche: str = "", search: str = "", include_ai: bool = True) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            where = []
            params: list[Any] = []
            if niche and niche.lower() != "all":
                where.append("LOWER(niche) = LOWER(?)")
                params.append(niche.strip())
            if not include_ai:
                where.append("is_ai_video = 0")
            if search.strip():
                q = f"%{search.strip()}%"
                where.append("(title LIKE ? OR niche LIKE ? OR keywords LIKE ? OR url LIKE ? OR notes LIKE ?)")
                params.extend([q, q, q, q, q])
            clause = f"WHERE {' AND '.join(where)}" if where else ""
            rows = conn.execute(
                f"SELECT * FROM portfolio_items {clause} ORDER BY niche ASC, item_type ASC, title ASC",
                params,
            ).fetchall()
            return [_row_to_portfolio_item(r) for r in rows]
        finally:
            conn.close()


def get_portfolio_item(item_id: int) -> Optional[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM portfolio_items WHERE id = ?", (item_id,)).fetchone()
            return _row_to_portfolio_item(row) if row else None
        finally:
            conn.close()


def create_portfolio_item(
    title: str,
    niche: str,
    url: str,
    item_type: str = "folder",
    keywords: str = "",
    is_ai_video: bool = False,
    notes: str = "",
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO portfolio_items
                    (title, niche, url, item_type, keywords, is_ai_video, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title.strip(),
                    niche.strip() or "General",
                    url.strip(),
                    item_type if item_type in ("folder", "video", "channel") else "folder",
                    keywords.strip(),
                    1 if is_ai_video else 0,
                    notes.strip(),
                    now_iso,
                    now_iso,
                ),
            )
            conn.commit()
            return get_portfolio_item(int(cur.lastrowid)) or {}
        finally:
            conn.close()


def update_portfolio_item(item_id: int, data: dict[str, Any]) -> Optional[dict[str, Any]]:
    now_iso = datetime.now(timezone.utc).isoformat()
    allowed = ("title", "niche", "url", "item_type", "keywords", "is_ai_video", "notes")
    sets = ["updated_at = ?"]
    params: list[Any] = [now_iso]
    for key in allowed:
        if key in data and data[key] is not None:
            val = (1 if data[key] else 0) if key == "is_ai_video" else str(data[key]).strip()
            sets.append(f"{key} = ?")
            params.append(val)
    params.append(item_id)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(f"UPDATE portfolio_items SET {', '.join(sets)} WHERE id = ?", params)
            conn.commit()
            return get_portfolio_item(item_id)
        finally:
            conn.close()


def delete_portfolio_item(item_id: int) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM portfolio_items WHERE id = ?", (item_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


# ---------------- Portfolio Routing Rules CRUD ----------------

def _row_to_portfolio_rule(row: sqlite3.Row, items_by_id: dict[int, dict[str, Any]]) -> dict[str, Any]:
    d = dict(row)
    ids = _safe_json_loads(d.pop("portfolio_item_ids_json", "[]"), [])
    d["portfolio_item_ids"] = [int(i) for i in ids if str(i).isdigit()]
    d["portfolio_items"] = [items_by_id[i] for i in d["portfolio_item_ids"] if i in items_by_id]
    d["enabled"] = bool(d.get("enabled"))
    return d


def list_portfolio_rules(only_enabled: bool = False) -> list[dict[str, Any]]:
    items_by_id = {item["id"]: item for item in list_portfolio_items(include_ai=True)}
    with _DB_LOCK:
        conn = _connect()
        try:
            clause = "WHERE enabled = 1" if only_enabled else ""
            rows = conn.execute(f"SELECT * FROM portfolio_rules {clause} ORDER BY created_at DESC").fetchall()
            return [_row_to_portfolio_rule(r, items_by_id) for r in rows]
        finally:
            conn.close()


def create_portfolio_rule(
    niche: str,
    keywords: str,
    portfolio_item_ids: list[int],
    note: str = "",
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    clean_ids = [int(i) for i in portfolio_item_ids]
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO portfolio_rules
                    (niche, keywords, portfolio_item_ids_json, note, enabled, hit_count, created_at)
                VALUES (?, ?, ?, ?, 1, 0, ?)
                """,
                (niche.strip(), keywords.strip(), json.dumps(clean_ids), note.strip(), now_iso),
            )
            conn.commit()
            rule_id = int(cur.lastrowid)
        finally:
            conn.close()
    rules = list_portfolio_rules()
    return next((r for r in rules if r["id"] == rule_id), {})


def toggle_portfolio_rule(rule_id: int, enabled: bool) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                "UPDATE portfolio_rules SET enabled = ? WHERE id = ?",
                (1 if enabled else 0, rule_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def increment_portfolio_rule_hit(rule_id: int) -> None:
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute("UPDATE portfolio_rules SET hit_count = hit_count + 1 WHERE id = ?", (rule_id,))
            conn.commit()
        finally:
            conn.close()


def delete_portfolio_rule(rule_id: int) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM portfolio_rules WHERE id = ?", (rule_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


# ---------------- Training Center: Examples, Style Rules, Niche Playbooks ----------------

def list_training_examples(search: str = "", limit: int = 200) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            where = ""
            params: list[Any] = []
            if search.strip():
                q = f"%{search.strip()}%"
                where = "WHERE job_title LIKE ? OR niche LIKE ? OR job_keywords LIKE ? OR user_final_letter LIKE ? OR change_summary LIKE ?"
                params.extend([q, q, q, q, q])
            params.append(limit)
            rows = conn.execute(
                f"SELECT * FROM training_examples {where} ORDER BY created_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def create_training_example(
    job_id: str,
    job_title: str,
    niche: str,
    job_keywords: str,
    original_ai_draft: str,
    user_final_letter: str,
    portfolio_used: str = "",
    change_summary: str = "",
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO training_examples
                    (job_id, job_title, niche, job_keywords, original_ai_draft,
                     user_final_letter, portfolio_used, change_summary, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    normalize_id_for_lookup(job_id) if job_id else "",
                    job_title.strip(),
                    niche.strip(),
                    job_keywords.strip(),
                    original_ai_draft.strip(),
                    user_final_letter.strip(),
                    portfolio_used.strip(),
                    change_summary.strip(),
                    now_iso,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM training_examples WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row) if row else {}
        finally:
            conn.close()


def update_training_example(example_id: int, data: dict[str, Any]) -> Optional[dict[str, Any]]:
    allowed = ("job_title", "niche", "job_keywords", "user_final_letter", "change_summary", "portfolio_used")
    sets = []
    params: list[Any] = []
    for k in allowed:
        if k in data and data[k] is not None:
            sets.append(f"{k} = ?")
            params.append(str(data[k]).strip())
    if not sets:
        return None
    params.append(example_id)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(f"UPDATE training_examples SET {', '.join(sets)} WHERE id = ?", params)
            conn.commit()
            row = conn.execute("SELECT * FROM training_examples WHERE id = ?", (example_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def delete_training_example(example_id: int) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM training_examples WHERE id = ?", (example_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def list_style_rules(only_enabled: bool = False) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            clause = "WHERE enabled = 1" if only_enabled else ""
            rows = conn.execute(
                f"SELECT * FROM style_rules {clause} ORDER BY enabled DESC, id DESC"
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["enabled"] = bool(d.get("enabled"))
                out.append(d)
            return out
        finally:
            conn.close()


def create_style_rule(title: str, category: str, rule_text: str, source: str = "user") -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO style_rules (title, category, rule_text, enabled, source, created_at, updated_at)
                VALUES (?, ?, ?, 1, ?, ?, ?)
                """,
                (title.strip(), category.strip() or "tone", rule_text.strip(), source, now_iso, now_iso),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM style_rules WHERE id = ?", (cur.lastrowid,)).fetchone()
            d = dict(row) if row else {}
            if d:
                d["enabled"] = bool(d.get("enabled"))
            return d
        finally:
            conn.close()


def update_style_rule(rule_id: int, data: dict[str, Any]) -> Optional[dict[str, Any]]:
    now_iso = datetime.now(timezone.utc).isoformat()
    sets = ["updated_at = ?"]
    params: list[Any] = [now_iso]
    for k in ("title", "category", "rule_text"):
        if k in data and data[k] is not None:
            sets.append(f"{k} = ?")
            params.append(str(data[k]).strip())
    if "enabled" in data and data["enabled"] is not None:
        sets.append("enabled = ?")
        params.append(1 if data["enabled"] else 0)
    params.append(rule_id)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(f"UPDATE style_rules SET {', '.join(sets)} WHERE id = ?", params)
            conn.commit()
            row = conn.execute("SELECT * FROM style_rules WHERE id = ?", (rule_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["enabled"] = bool(d.get("enabled"))
            return d
        finally:
            conn.close()


def delete_style_rule(rule_id: int) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM style_rules WHERE id = ?", (rule_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def list_niche_playbooks(only_enabled: bool = False) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            clause = "WHERE enabled = 1" if only_enabled else ""
            rows = conn.execute(f"SELECT * FROM niche_playbooks {clause} ORDER BY niche ASC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["enabled"] = bool(d.get("enabled"))
                out.append(d)
            return out
        finally:
            conn.close()


def upsert_niche_playbook(
    niche: str,
    title: str,
    keywords: str,
    instructions: str,
    enabled: bool = True,
    playbook_id: Optional[int] = None,
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            if playbook_id is not None:
                conn.execute(
                    """
                    UPDATE niche_playbooks
                    SET niche = ?, title = ?, keywords = ?, instructions = ?, enabled = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (niche.strip(), title.strip(), keywords.strip(), instructions.strip(), 1 if enabled else 0, now_iso, playbook_id),
                )
                target_id = playbook_id
            else:
                cur = conn.execute(
                    """
                    INSERT INTO niche_playbooks (niche, title, keywords, instructions, enabled, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(niche) DO UPDATE SET
                        title=excluded.title,
                        keywords=excluded.keywords,
                        instructions=excluded.instructions,
                        enabled=excluded.enabled,
                        updated_at=excluded.updated_at
                    """,
                    (niche.strip(), title.strip(), keywords.strip(), instructions.strip(), 1 if enabled else 0, now_iso),
                )
                row_lookup = conn.execute("SELECT id FROM niche_playbooks WHERE niche = ?", (niche.strip(),)).fetchone()
                target_id = int(row_lookup["id"]) if row_lookup else int(cur.lastrowid)
            conn.commit()
            row = conn.execute("SELECT * FROM niche_playbooks WHERE id = ?", (target_id,)).fetchone()
            d = dict(row) if row else {}
            if d:
                d["enabled"] = bool(d.get("enabled"))
            return d
        finally:
            conn.close()


def delete_niche_playbook(playbook_id: int) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM niche_playbooks WHERE id = ?", (playbook_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


# ---------------- Phase 2: Proposals Tracker CRUD ----------------

def _row_to_proposal(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    cv = d.get("client_viewed")
    d["client_viewed"] = None if cv is None else bool(cv)
    clean_jid = exact_job_id(d.get("job_id") or "")
    d["job_id"] = clean_jid
    d["details_url"] = build_details_url(clean_jid) if clean_jid else ""
    d["apply_url"] = build_apply_url(clean_jid) if clean_jid else ""
    d["raw_payload"] = _safe_json_loads(d.pop("raw_payload_json", "{}"), {})
    return d


def list_proposals(status_filter: str = "all", search: str = "", limit: int = 200) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            where = []
            params: list[Any] = []
            if status_filter and status_filter != "all":
                where.append("status = ?")
                params.append(status_filter)
            if search.strip():
                q = f"%{search.strip()}%"
                where.append("(job_title LIKE ? OR client_name LIKE ? OR cover_letter_sent LIKE ? OR portfolio_used LIKE ? OR job_id LIKE ?)")
                params.extend([q, q, q, q, q])
            clause = f"WHERE {' AND '.join(where)}" if where else ""
            params.append(limit)
            rows = conn.execute(
                f"SELECT * FROM proposals {clause} ORDER BY updated_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [_row_to_proposal(r) for r in rows]
        finally:
            conn.close()


def get_proposal(proposal_id: str) -> Optional[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
            return _row_to_proposal(row) if row else None
        finally:
            conn.close()


def find_proposal_by_job(job_id: str = "", job_title: str = "") -> Optional[dict[str, Any]]:
    clean_jid = exact_job_id(job_id) if job_id else ""
    with _DB_LOCK:
        conn = _connect()
        try:
            if clean_jid:
                row = conn.execute(
                    "SELECT * FROM proposals WHERE job_id = ? ORDER BY updated_at DESC LIMIT 1",
                    (clean_jid,),
                ).fetchone()
                if row:
                    return _row_to_proposal(row)
            if job_title.strip():
                row = conn.execute(
                    "SELECT * FROM proposals WHERE LOWER(job_title) = LOWER(?) ORDER BY updated_at DESC LIMIT 1",
                    (job_title.strip(),),
                ).fetchone()
                if row:
                    return _row_to_proposal(row)
            return None
        finally:
            conn.close()


def upsert_proposal(data: dict[str, Any]) -> tuple[dict[str, Any], Optional[str], bool]:
    """
    Insert or update a proposal record.
    Returns (saved_record, previous_status, status_changed).
    Preserves locally recorded cover_letter_sent / portfolio_used when MCP payload omits them.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    clean_jid = exact_job_id(data.get("job_id") or "")
    prop_id = str(data.get("proposal_id") or (f"local_{clean_jid}" if clean_jid else "")).strip()
    if not prop_id:
        raise ValueError("proposal_id or job_id is required")

    valid_statuses = ("sent", "viewed", "message_received", "hired", "declined")
    new_status = str(data.get("status") or "sent").strip().lower()
    if new_status not in valid_statuses:
        new_status = "sent"

    with _DB_LOCK:
        conn = _connect()
        try:
            existing_row = conn.execute("SELECT * FROM proposals WHERE proposal_id = ?", (prop_id,)).fetchone()
            # Also merge a local_{job_id} placeholder if MCP returns the real proposal_id
            if not existing_row and clean_jid and not prop_id.startswith("local_"):
                local_row = conn.execute(
                    "SELECT * FROM proposals WHERE proposal_id = ?",
                    (f"local_{clean_jid}",),
                ).fetchone()
                if local_row:
                    existing_row = local_row
                    conn.execute("DELETE FROM proposals WHERE proposal_id = ?", (f"local_{clean_jid}",))

            prev_status = str(existing_row["status"]) if existing_row else None
            status_changed = prev_status is not None and prev_status != new_status

            cover_letter_sent = (data.get("cover_letter_sent") or "").strip() or (
                existing_row["cover_letter_sent"] if existing_row else ""
            )
            portfolio_used = (data.get("portfolio_used") or "").strip() or (
                existing_row["portfolio_used"] if existing_row else ""
            )
            client_name = (data.get("client_name") or "").strip() or (
                existing_row["client_name"] if existing_row else ""
            )
            budget_or_rate = (data.get("budget_or_rate") or "").strip() or (
                existing_row["budget_or_rate"] if existing_row else ""
            )
            last_message_at = (data.get("last_message_at") or "").strip() or (
                existing_row["last_message_at"] if existing_row else ""
            )

            cv = data.get("client_viewed")
            if cv is None and existing_row is not None:
                cv_db = existing_row["client_viewed"]
            else:
                cv_db = 1 if cv is True else (0 if cv is False else None)

            created_at = existing_row["created_at"] if existing_row else now_iso
            updated_at = str(data.get("updated_at") or now_iso)

            conn.execute(
                """
                INSERT INTO proposals (
                    proposal_id, job_id, job_title, status, client_viewed,
                    last_message_at, cover_letter_sent, portfolio_used,
                    client_name, budget_or_rate, source, raw_payload_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(proposal_id) DO UPDATE SET
                    job_id=excluded.job_id,
                    job_title=excluded.job_title,
                    status=excluded.status,
                    client_viewed=excluded.client_viewed,
                    last_message_at=excluded.last_message_at,
                    cover_letter_sent=excluded.cover_letter_sent,
                    portfolio_used=excluded.portfolio_used,
                    client_name=excluded.client_name,
                    budget_or_rate=excluded.budget_or_rate,
                    source=excluded.source,
                    raw_payload_json=excluded.raw_payload_json,
                    updated_at=excluded.updated_at
                """,
                (
                    prop_id,
                    clean_jid,
                    str(data.get("job_title") or (existing_row["job_title"] if existing_row else "Upwork Proposal")).strip(),
                    new_status,
                    cv_db,
                    last_message_at,
                    cover_letter_sent,
                    portfolio_used,
                    client_name,
                    budget_or_rate,
                    str(data.get("source") or "mcp"),
                    json.dumps(data.get("raw_payload") or {}, ensure_ascii=False),
                    created_at,
                    updated_at,
                ),
            )
            conn.commit()
            saved = get_proposal(prop_id) or {}
            return saved, prev_status, status_changed
        finally:
            conn.close()


def delete_proposal(proposal_id: str) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM proposals WHERE proposal_id = ?", (proposal_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


# ---------------- Phase 2: Hired Jobs (Winning Proposals) CRUD ----------------

def _row_to_hired_job(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    clean_jid = exact_job_id(d.get("job_id") or "")
    d["job_id"] = clean_jid
    d["details_url"] = build_details_url(clean_jid) if clean_jid else ""
    d["raw_payload"] = _safe_json_loads(d.pop("raw_payload_json", "{}"), {})
    return d


def list_hired_jobs(search: str = "", limit: int = 200) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            where = ""
            params: list[Any] = []
            if search.strip():
                q = f"%{search.strip()}%"
                where = "WHERE job_title LIKE ? OR niche LIKE ? OR keywords LIKE ? OR client_name LIKE ? OR cover_letter_sent LIKE ? OR portfolio_links_used LIKE ?"
                params.extend([q, q, q, q, q, q])
            params.append(limit)
            rows = conn.execute(
                f"SELECT * FROM hired_jobs {where} ORDER BY hired_at DESC, created_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [_row_to_hired_job(r) for r in rows]
        finally:
            conn.close()


def upsert_hired_job(data: dict[str, Any]) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    clean_jid = exact_job_id(data.get("job_id") or "")
    contract_id = str(data.get("contract_id") or (f"hired_{clean_jid}" if clean_jid else f"manual_{int(datetime.now().timestamp())}")).strip()

    with _DB_LOCK:
        conn = _connect()
        try:
            existing = conn.execute("SELECT * FROM hired_jobs WHERE contract_id = ?", (contract_id,)).fetchone()
            cover_letter = (data.get("cover_letter_sent") or "").strip() or (existing["cover_letter_sent"] if existing else "")
            portfolio_links = (data.get("portfolio_links_used") or "").strip() or (existing["portfolio_links_used"] if existing else "")
            niche = (data.get("niche") or "").strip() or (existing["niche"] if existing else "")
            keywords = (data.get("keywords") or "").strip() or (existing["keywords"] if existing else "")
            client_name = (data.get("client_name") or "").strip() or (existing["client_name"] if existing else "")
            client_country = (data.get("client_country") or "").strip() or (existing["client_country"] if existing else "")
            budget_or_rate = (data.get("budget_or_rate") or "").strip() or (existing["budget_or_rate"] if existing else "")
            hired_at = (data.get("hired_at") or "").strip() or (existing["hired_at"] if existing else now_iso)
            created_at = existing["created_at"] if existing else now_iso

            conn.execute(
                """
                INSERT INTO hired_jobs (
                    contract_id, job_id, job_title, niche, keywords,
                    client_name, client_country, budget_or_rate,
                    cover_letter_sent, portfolio_links_used, hired_at,
                    source, raw_payload_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(contract_id) DO UPDATE SET
                    job_id=excluded.job_id,
                    job_title=excluded.job_title,
                    niche=excluded.niche,
                    keywords=excluded.keywords,
                    client_name=excluded.client_name,
                    client_country=excluded.client_country,
                    budget_or_rate=excluded.budget_or_rate,
                    cover_letter_sent=excluded.cover_letter_sent,
                    portfolio_links_used=excluded.portfolio_links_used,
                    hired_at=excluded.hired_at,
                    source=excluded.source,
                    raw_payload_json=excluded.raw_payload_json,
                    updated_at=excluded.updated_at
                """,
                (
                    contract_id,
                    clean_jid,
                    str(data.get("job_title") or "Hired Upwork Job").strip(),
                    niche,
                    keywords,
                    client_name,
                    client_country,
                    budget_or_rate,
                    cover_letter,
                    portfolio_links,
                    hired_at,
                    str(data.get("source") or "mcp"),
                    json.dumps(data.get("raw_payload") or {}, ensure_ascii=False),
                    created_at,
                    now_iso,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM hired_jobs WHERE contract_id = ?", (contract_id,)).fetchone()
            return _row_to_hired_job(row) if row else {}
        finally:
            conn.close()


def delete_hired_job(contract_id: str) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM hired_jobs WHERE contract_id = ?", (contract_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


# ---------------- Phase 2: Past Work Submission Links & Voice Snippets CRUD ----------------

def _row_to_past_link(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["enabled"] = bool(d.get("enabled"))
    d["is_ai_video"] = bool(d.get("is_ai_video"))
    return d


def list_past_work_links(
    search: str = "",
    only_enabled: bool = False,
    include_ai: bool = True,
    limit: int = 300,
) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            where = []
            params: list[Any] = []
            if only_enabled:
                where.append("enabled = 1")
            if not include_ai:
                where.append("is_ai_video = 0")
            if search.strip():
                q = f"%{search.strip()}%"
                where.append("(title LIKE ? OR job_title LIKE ? OR client_name LIKE ? OR niche LIKE ? OR keywords LIKE ? OR url LIKE ? OR context_snippet LIKE ?)")
                params.extend([q, q, q, q, q, q, q])
            clause = f"WHERE {' AND '.join(where)}" if where else ""
            params.append(limit)
            rows = conn.execute(
                f"SELECT * FROM past_work_links {clause} ORDER BY shared_at DESC, created_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [_row_to_past_link(r) for r in rows]
        finally:
            conn.close()


def upsert_past_work_link(data: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Insert or enrich an auto-collected past-work submission link. Returns (row, was_created)."""
    now_iso = datetime.now(timezone.utc).isoformat()
    url = str(data.get("url") or "").strip().rstrip(".,;:")
    if not url:
        raise ValueError("url is required")

    with _DB_LOCK:
        conn = _connect()
        try:
            existing = conn.execute("SELECT * FROM past_work_links WHERE url = ?", (url,)).fetchone()
            was_created = existing is None
            if existing:
                conn.execute(
                    """
                    UPDATE past_work_links
                    SET job_title = COALESCE(NULLIF(job_title, ''), ?),
                        client_name = COALESCE(NULLIF(client_name, ''), ?),
                        niche = COALESCE(NULLIF(niche, ''), ?),
                        keywords = COALESCE(NULLIF(keywords, ''), ?),
                        context_snippet = COALESCE(NULLIF(context_snippet, ''), ?),
                        shared_at = COALESCE(NULLIF(shared_at, ''), ?),
                        updated_at = ?
                    WHERE url = ?
                    """,
                    (
                        str(data.get("job_title") or "").strip(),
                        str(data.get("client_name") or "").strip(),
                        str(data.get("niche") or "").strip(),
                        str(data.get("keywords") or "").strip(),
                        str(data.get("context_snippet") or "").strip(),
                        str(data.get("shared_at") or "").strip(),
                        now_iso,
                        url,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO past_work_links (
                        url, platform, title, job_title, client_name, niche,
                        keywords, context_snippet, room_id, shared_at,
                        is_ai_video, enabled, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        url,
                        str(data.get("platform") or "drive").strip().lower(),
                        str(data.get("title") or data.get("job_title") or "Past Work Submission").strip(),
                        str(data.get("job_title") or "").strip(),
                        str(data.get("client_name") or "").strip(),
                        str(data.get("niche") or "General").strip(),
                        str(data.get("keywords") or "").strip(),
                        str(data.get("context_snippet") or "").strip(),
                        str(data.get("room_id") or "").strip(),
                        str(data.get("shared_at") or now_iso).strip(),
                        1 if data.get("is_ai_video") else 0,
                        now_iso,
                        now_iso,
                    ),
                )
            conn.commit()
            row = conn.execute("SELECT * FROM past_work_links WHERE url = ?", (url,)).fetchone()
            return (_row_to_past_link(row) if row else {}), was_created
        finally:
            conn.close()


def update_past_work_link(link_id: int, data: dict[str, Any]) -> Optional[dict[str, Any]]:
    now_iso = datetime.now(timezone.utc).isoformat()
    sets = ["updated_at = ?"]
    params: list[Any] = [now_iso]
    for k in ("title", "job_title", "client_name", "niche", "keywords", "context_snippet", "url", "platform"):
        if k in data and data[k] is not None:
            sets.append(f"{k} = ?")
            params.append(str(data[k]).strip())
    for bk in ("enabled", "is_ai_video"):
        if bk in data and data[bk] is not None:
            sets.append(f"{bk} = ?")
            params.append(1 if data[bk] else 0)
    params.append(link_id)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(f"UPDATE past_work_links SET {', '.join(sets)} WHERE id = ?", params)
            conn.commit()
            row = conn.execute("SELECT * FROM past_work_links WHERE id = ?", (link_id,)).fetchone()
            return _row_to_past_link(row) if row else None
        finally:
            conn.close()


def delete_past_work_link(link_id: int) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM past_work_links WHERE id = ?", (link_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def list_voice_snippets(limit: int = 80) -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT * FROM voice_snippets ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def upsert_voice_snippet(snippet_hash: str, text: str, niche: str = "", source_context: str = "") -> bool:
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO voice_snippets (snippet_hash, text, niche, source_context, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (snippet_hash, text.strip(), niche.strip(), source_context.strip(), now_iso),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def delete_voice_snippet(snippet_id: int) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM voice_snippets WHERE id = ?", (snippet_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


# ---------------- Cover Letter AI Chat & Chat-Learned Rules ----------------

def _row_to_chat_rule(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["enabled"] = bool(d.get("enabled"))
    return d


def _hydrate_chat_row(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["applied"] = bool(d.get("applied"))
    rule_ids = _safe_json_loads(d.pop("learned_rule_ids_json", "[]"), [])
    clean_ids = [int(x) for x in rule_ids if str(x).isdigit()]
    rules: list[dict[str, Any]] = []
    if clean_ids:
        placeholders = ",".join("?" for _ in clean_ids)
        r_rows = conn.execute(
            f"SELECT * FROM chat_learned_rules WHERE id IN ({placeholders}) ORDER BY id ASC",
            clean_ids,
        ).fetchall()
        rules = [_row_to_chat_rule(r) for r in r_rows]
    d["learned_rules"] = rules
    return d


def list_cover_letter_chat(job_id: str) -> list[dict[str, Any]]:
    norm = normalize_id_for_lookup(job_id)
    with _DB_LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT * FROM cover_letter_chats WHERE job_id = ? ORDER BY id ASC",
                (norm,),
            ).fetchall()
            return [_hydrate_chat_row(conn, r) for r in rows]
        finally:
            conn.close()


def get_cover_letter_chat_message(msg_id: int) -> Optional[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM cover_letter_chats WHERE id = ? LIMIT 1",
                (int(msg_id),),
            ).fetchone()
            return _hydrate_chat_row(conn, row) if row else None
        finally:
            conn.close()


def add_cover_letter_chat_message(
    job_id: str,
    role: str,
    message: str,
    proposed_letter: str = "",
    learned_rule_ids: Optional[list[int]] = None,
) -> dict[str, Any]:
    norm = normalize_id_for_lookup(job_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO cover_letter_chats (
                    job_id, role, message, proposed_letter, applied, learned_rule_ids_json, created_at
                ) VALUES (?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    norm,
                    role.strip().lower(),
                    (message or "").strip(),
                    (proposed_letter or "").strip(),
                    json.dumps([int(x) for x in (learned_rule_ids or [])], ensure_ascii=False),
                    now_iso,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM cover_letter_chats WHERE id = ?", (cur.lastrowid,)).fetchone()
            return _hydrate_chat_row(conn, row) if row else {}
        finally:
            conn.close()


def mark_chat_message_applied(msg_id: int, job_id: str) -> Optional[dict[str, Any]]:
    norm = normalize_id_for_lookup(job_id)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                "UPDATE cover_letter_chats SET applied = 1 WHERE id = ? AND job_id = ?",
                (int(msg_id), norm),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM cover_letter_chats WHERE id = ? AND job_id = ?",
                (int(msg_id), norm),
            ).fetchone()
            return _hydrate_chat_row(conn, row) if row else None
        finally:
            conn.close()


def get_chat_counts_map() -> dict[str, int]:
    with _DB_LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT job_id, COUNT(*) as cnt FROM cover_letter_chats GROUP BY job_id"
            ).fetchall()
            return {str(r["job_id"]): int(r["cnt"]) for r in rows}
        finally:
            conn.close()


def create_chat_learned_rule(
    niche: str,
    rule_text: str,
    source_job_id: str = "",
    source_instruction: str = "",
) -> dict[str, Any]:
    clean_niche = (niche or "global").strip() or "global"
    if clean_niche.lower() in ("all", "general", "any", "global"):
        clean_niche = "global"
    clean_rule = (rule_text or "").strip()
    now_iso = datetime.now(timezone.utc).isoformat()
    norm_job = normalize_id_for_lookup(source_job_id) if source_job_id else ""

    with _DB_LOCK:
        conn = _connect()
        try:
            existing = conn.execute(
                """
                SELECT * FROM chat_learned_rules
                WHERE LOWER(niche) = LOWER(?) AND LOWER(rule_text) = LOWER(?)
                LIMIT 1
                """,
                (clean_niche, clean_rule),
            ).fetchone()
            if existing:
                if not existing["enabled"]:
                    conn.execute("UPDATE chat_learned_rules SET enabled = 1 WHERE id = ?", (existing["id"],))
                    conn.commit()
                    existing = conn.execute(
                        "SELECT * FROM chat_learned_rules WHERE id = ?", (existing["id"],)
                    ).fetchone()
                return _row_to_chat_rule(existing) if existing else {}

            cur = conn.execute(
                """
                INSERT INTO chat_learned_rules (
                    niche, rule_text, source_job_id, source_instruction, enabled, created_at
                ) VALUES (?, ?, ?, ?, 1, ?)
                """,
                (clean_niche, clean_rule, norm_job, (source_instruction or "").strip()[:300], now_iso),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM chat_learned_rules WHERE id = ?", (cur.lastrowid,)).fetchone()
            return _row_to_chat_rule(row) if row else {}
        finally:
            conn.close()


def list_chat_learned_rules(only_enabled: bool = False, search: str = "") -> list[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            where = []
            params: list[Any] = []
            if only_enabled:
                where.append("enabled = 1")
            if search.strip():
                q = f"%{search.strip()}%"
                where.append("(niche LIKE ? OR rule_text LIKE ? OR source_instruction LIKE ?)")
                params.extend([q, q, q])
            clause = f"WHERE {' AND '.join(where)}" if where else ""
            rows = conn.execute(
                f"SELECT * FROM chat_learned_rules {clause} ORDER BY id DESC",
                params,
            ).fetchall()
            return [_row_to_chat_rule(r) for r in rows]
        finally:
            conn.close()


def toggle_chat_learned_rule(rule_id: int, enabled: bool) -> Optional[dict[str, Any]]:
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                "UPDATE chat_learned_rules SET enabled = ? WHERE id = ?",
                (1 if enabled else 0, int(rule_id)),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM chat_learned_rules WHERE id = ?", (int(rule_id),)).fetchone()
            return _row_to_chat_rule(row) if row else None
        finally:
            conn.close()


def delete_chat_learned_rule(rule_id: int) -> bool:
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM chat_learned_rules WHERE id = ?", (int(rule_id),))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
