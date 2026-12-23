"""Full-Feature Antigravity MCP Server for Ash Upwork Job Hunter (18 Tools + 4 Resources).

Supports Dual-Mode Execution:
  1. Live GUI Sync: detects active Ash Upwork Job Hunter FastAPI server on http://127.0.0.1:8000
     and proxies reads/mutations through the local HTTP API so the desktop UI, SSE events,
     scheduler, Upwork MCP session, and Cloud Sync stay 100% live-synced.
  2. Headless Fallback: operates directly against `%APPDATA%\\AshUpworkJobHunter\\nova_jobs.db`
     and `config.json` when the desktop GUI is closed.

Safety Rules (Non-Negotiable):
  - NEVER auto-submits proposals on Upwork.
  - NEVER messages clients automatically.
  - NEVER alters Upwork Job IDs when building Apply / Details URLs.

CRITICAL: Strictly zero stdout pollution — all internal logs go to `sys.stderr` so JSON-RPC
over `stdio` stays 100% clean.
"""
from __future__ import annotations

import json
import logging
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

# Route ALL logging strictly to stderr BEFORE importing any app modules
logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    force=True,
)
logger = logging.getLogger("ashupwork.mcp")

try:
    from mcp.server.mcpserver import MCPServer as FastMCP  # mcp >= 2.0
except ImportError:
    from mcp.server.fastmcp import FastMCP  # mcp 1.x fallback

from backend.config_manager import load_config
from backend.database import (
    create_portfolio_item,
    create_style_rule,
    create_training_example,
    get_job_by_id,
    get_usage_summary,
    init_db,
    list_chat_learned_rules,
    list_hired_jobs,
    list_jobs as db_list_jobs,
    list_niche_playbooks,
    list_past_work_links,
    list_portfolio_items,
    list_portfolio_rules,
    list_proposals as db_list_proposals,
    list_rejected_jobs as db_list_rejected_jobs,
    list_style_rules,
    list_training_examples,
    update_job_content,
    update_job_status as db_update_job_status,
)
from version import APP_NAME, APP_VERSION, CLOUD_SYNC_URL

MCP_TOOL_COUNT = 18
LIVE_GUI_BASE_URL = "http://127.0.0.1:8000"

mcp = FastMCP(
    APP_NAME,
    instructions=(
        "Local desktop controller for Ash Upwork Job Hunter (by Jamil Mollick). "
        "Inspect passing Upwork jobs, Bangla summaries, warnings, screening answers, attachments, "
        "rejected jobs, tracked proposals, portfolio items/rules, and Training Center data. "
        "Edit or AI-chat refine cover letters, rescue rejected jobs, trigger scans/backfills, "
        "pause/resume the background scanner, and trigger 24/7 Cloud Sync. "
        "HARD SAFETY RULES: Never submit proposals or message clients automatically; "
        "always preserve exact Upwork job IDs and Apply/Details URLs."
    ),
)


# ==================== Dual-Mode Backend Helpers (Live GUI Proxy + Headless) ====================


def _discover_live_gui_url() -> Optional[str]:
    """Return `http://127.0.0.1:8000` if Ash Upwork Job Hunter desktop server is running."""
    try:
        req = urllib.request.Request(
            f"{LIVE_GUI_BASE_URL}/api/health",
            headers={"User-Agent": f"AshUpworkJobHunter-MCP/{APP_VERSION}"},
        )
        with urllib.request.urlopen(req, timeout=0.6) as resp:
            if resp.status == 200:
                return LIVE_GUI_BASE_URL
    except Exception:
        return None
    return None


def _gui_request(
    method: str,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    timeout: float = 90.0,
) -> Optional[Dict[str, Any]]:
    base = _discover_live_gui_url()
    if not base:
        return None
    url = f"{base}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"User-Agent": f"AshUpworkJobHunter-MCP/{APP_VERSION}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {"ok": True}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Live GUI API {method} {path} failed ({exc.code}): {detail[:300]}") from exc
    except Exception:
        return None


def _ensure_headless_db() -> None:
    try:
        init_db()
    except Exception:
        pass


def _strip_em_dashes(text: str) -> str:
    return (text or "").replace("\u2014", " - ").replace("\u2013", "-")


def _compact_job_summary(job: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "job_id": job.get("job_id"),
        "title": job.get("title"),
        "status": job.get("status"),
        "budget": job.get("budget_display") or job.get("budget"),
        "country": job.get("country"),
        "connects": job.get("connects"),
        "posted_bd": job.get("posted_bd") or job.get("posted_at"),
        "warning_count": len(job.get("warnings") or []),
        "warnings": job.get("warnings") or [],
        "apply_url": job.get("apply_url"),
        "details_url": job.get("details_url"),
        "rescued": bool(job.get("rescued", False)),
    }


# ==================== 1. App Status & Health ====================


@mcp.tool()
def get_app_status() -> Dict[str, Any]:
    """Return Ash Upwork Job Hunter status: live GUI state, Upwork MCP status, Connects balance, scanner countdown, today's Gemini API cost, and Cloud Sync status."""
    live = _gui_request("GET", "/api/state", timeout=6.0)
    if live is not None:
        return {
            "mode": "live_gui",
            "app_name": APP_NAME,
            "version": live.get("app_version") or APP_VERSION,
            "mcp": live.get("mcp"),
            "scheduler": live.get("scheduler"),
            "usage": live.get("usage"),
            "connects_balance": live.get("connects_balance"),
            "cloud_sync": live.get("cloud_sync"),
            "counts": live.get("counts"),
        }

    _ensure_headless_db()
    cfg = load_config()
    return {
        "mode": "headless_db",
        "app_name": APP_NAME,
        "version": APP_VERSION,
        "gui_running": False,
        "note": "Desktop GUI is not currently running on 127.0.0.1:8000. Read/edit DB tools work offline; launch Ash Upwork Job Hunter for live scans or Upwork MCP sync.",
        "gemini_model": cfg.gemini_model,
        "gemini_key_configured": bool(cfg.gemini_api_key),
        "active_upwork_account": {
            "org_uid": cfg.mcp.org_uid,
            "org_name": cfg.mcp.org_name,
            "org_role": cfg.mcp.org_role,
        },
        "scanner_paused": cfg.scheduler_paused,
        "scan_interval_minutes": cfg.scan_interval_minutes,
        "connects_balance": cfg.last_connects_balance,
        "cloud_sync_url": CLOUD_SYNC_URL,
        "cloud_sync_enabled": cfg.cloud_sync_enabled,
        "usage": get_usage_summary(),
    }


# ==================== 2-6. Job Feed & Cover Letter Tools ====================


@mcp.tool()
def list_jobs(
    status: str = "all",
    search: str = "",
    limit: int = 30,
) -> Dict[str, Any]:
    """List passing Upwork jobs from the Job Feed.

    Args:
        status: Filter by 'all', 'new', 'saved', 'applied', or 'dismissed'.
        search: Optional keyword search across title, description, country, or summary.
        limit: Max jobs to return (1-100, default 30).
    """
    clamped = max(1, min(int(limit), 100))
    status_norm = (status or "all").strip().lower()
    qs = urllib.parse.urlencode({"status": status_norm, "search": search or "", "limit": clamped})
    live = _gui_request("GET", f"/api/jobs?{qs}", timeout=10.0)
    if live is not None:
        jobs = live.get("jobs") or []
        return {
            "mode": "live_gui",
            "total": len(jobs),
            "jobs": [_compact_job_summary(j) for j in jobs[:clamped]],
        }

    _ensure_headless_db()
    sf = None if status_norm == "all" else status_norm
    jobs = db_list_jobs(status_filter=sf, search=search or "", limit=clamped)
    return {
        "mode": "headless_db",
        "total": len(jobs),
        "jobs": [_compact_job_summary(j) for j in jobs],
    }


@mcp.tool()
def get_job_details(job_id: str) -> Dict[str, Any]:
    """Return full details for a passing job: description, client stats, warnings, Bangla summary, portfolio note, cover letter, screening answers, attachments, and Upwork URLs."""
    jid = (job_id or "").strip()
    if not jid:
        return {"ok": False, "error": "job_id is required."}

    live = _gui_request("GET", f"/api/jobs/{urllib.parse.quote(jid, safe='')}", timeout=10.0)
    if live is not None and live.get("job"):
        return {"ok": True, "mode": "live_gui", "job": live["job"]}

    _ensure_headless_db()
    job = get_job_by_id(jid)
    if not job:
        return {"ok": False, "error": f"Job '{jid}' not found in passing jobs."}
    return {"ok": True, "mode": "headless_db", "job": job}


@mcp.tool()
def update_job_status(job_id: str, status: str) -> Dict[str, Any]:
    """Update a job's status to 'new', 'saved', 'applied', or 'dismissed' (never auto-submits on Upwork)."""
    jid = (job_id or "").strip()
    st = (status or "").strip().lower()
    if st not in {"new", "saved", "applied", "dismissed"}:
        return {"ok": False, "error": "status must be one of: new, saved, applied, dismissed."}

    live = _gui_request("PATCH", f"/api/jobs/{urllib.parse.quote(jid, safe='')}", {"status": st}, timeout=15.0)
    if live is not None:
        return {"ok": True, "mode": "live_gui", "job_id": jid, "status": st}

    _ensure_headless_db()
    updated = db_update_job_status(jid, st)
    if not updated:
        return {"ok": False, "error": f"Job '{jid}' not found."}
    return {"ok": True, "mode": "headless_db", "job_id": jid, "status": st}


@mcp.tool()
def update_cover_letter(
    job_id: str,
    cover_letter: str,
    save_as_training: bool = True,
    change_note: str = "",
) -> Dict[str, Any]:
    """Save an edited cover letter for a job (automatically strips em dashes). When save_as_training=True, logs the Before -> After edit into Training Center."""
    jid = (job_id or "").strip()
    cleaned = _strip_em_dashes(cover_letter).strip()
    if not jid or not cleaned:
        return {"ok": False, "error": "job_id and cover_letter are required."}

    if save_as_training:
        live = _gui_request(
            "POST",
            f"/api/jobs/{urllib.parse.quote(jid, safe='')}/save-and-train",
            {"cover_letter": cleaned, "change_note": change_note or "Edited via Antigravity MCP", "summarize_with_ai": False},
            timeout=20.0,
        )
        if live is not None:
            return {"ok": True, "mode": "live_gui", "trained": True, "job_id": jid, "word_count": len(cleaned.split())}
    else:
        live = _gui_request(
            "PATCH",
            f"/api/jobs/{urllib.parse.quote(jid, safe='')}",
            {"cover_letter": cleaned},
            timeout=15.0,
        )
        if live is not None:
            return {"ok": True, "mode": "live_gui", "trained": False, "job_id": jid, "word_count": len(cleaned.split())}

    _ensure_headless_db()
    existing = get_job_by_id(jid)
    if not existing:
        return {"ok": False, "error": f"Job '{jid}' not found."}
    original_draft = existing.get("cover_letter") or ""
    update_job_content(jid, cover_letter=cleaned)
    if save_as_training and original_draft.strip() and original_draft.strip() != cleaned:
        create_training_example(
            job_id=jid,
            job_title=existing.get("title") or "",
            niche=existing.get("niche") or "General Video Editing",
            job_keywords=existing.get("skills") or [],
            original_ai_draft=original_draft,
            user_final_letter=cleaned,
            portfolio_used=existing.get("portfolio_note") or "",
            change_summary=change_note or "Edited via Antigravity MCP",
        )
    return {"ok": True, "mode": "headless_db", "trained": save_as_training, "job_id": jid, "word_count": len(cleaned.split())}


@mcp.tool()
def chat_refine_cover_letter(
    job_id: str,
    instruction: str,
    auto_apply: bool = False,
) -> Dict[str, Any]:
    """Send a multi-turn AI Chat refinement instruction for a job's cover letter (e.g. 'Make shorter and quote $60').

    Requires the live desktop app running on 127.0.0.1:8000. If auto_apply=True and Gemini produces a
    revised cover letter, immediately applies it to the job draft and records it in Training Center.
    """
    jid = (job_id or "").strip()
    msg = (instruction or "").strip()
    if not jid or not msg:
        return {"ok": False, "error": "job_id and instruction are required."}

    res = _gui_request(
        "POST",
        f"/api/jobs/{urllib.parse.quote(jid, safe='')}/chat",
        {"message": msg},
        timeout=90.0,
    )
    if res is None:
        return {"ok": False, "error": "Ash Upwork Job Hunter desktop app must be running for AI Chat refinement."}

    assistant_msg = res.get("assistant_message") or {}
    applied = False
    if auto_apply and assistant_msg.get("id") and assistant_msg.get("proposed_letter"):
        apply_res = _gui_request(
            "POST",
            f"/api/jobs/{urllib.parse.quote(jid, safe='')}/chat/{assistant_msg['id']}/apply",
            {},
            timeout=25.0,
        )
        applied = bool(apply_res)

    return {
        "ok": True,
        "job_id": jid,
        "assistant_reply": assistant_msg.get("message") or "",
        "proposed_letter": assistant_msg.get("proposed_letter"),
        "learned_rules": res.get("learned_rules") or [],
        "applied": applied,
    }


# ==================== 7-8. Rejected Log & Rescue ====================


@mcp.tool()
def list_rejected_jobs(
    stage: str = "all",
    search: str = "",
    limit: int = 40,
) -> Dict[str, Any]:
    """List rejected Upwork jobs from the Rejected Log.

    Args:
        stage: 'all', 'local_stage1' ($0 local rejects), or 'gemini_stage3' (AI rejects).
        search: Optional search across title, reason, country, or budget.
        limit: Max rows to return (1-150, default 40).
    """
    clamped = max(1, min(int(limit), 150))
    st = (stage or "all").strip()
    qs = urllib.parse.urlencode({"stage": st, "search": search or "", "limit": clamped})
    live = _gui_request("GET", f"/api/rejected?{qs}", timeout=10.0)
    if live is not None:
        rows = live.get("rejected_jobs") or live.get("jobs") or []
        return {"mode": "live_gui", "total": len(rows), "rejected_jobs": rows[:clamped]}

    _ensure_headless_db()
    rows = db_list_rejected_jobs(stage=st, search=search or "", limit=clamped)
    return {"mode": "headless_db", "total": len(rows), "rejected_jobs": rows}


@mcp.tool()
def rescue_rejected_job(job_id: str) -> Dict[str, Any]:
    """Bypass local Stage 1/2 filters on a rejected job ID, force Gemini Stage 3 analysis, move it to the active Job Feed, and sync to Cloud Hub."""
    jid = (job_id or "").strip()
    if not jid:
        return {"ok": False, "error": "job_id is required."}

    res = _gui_request("POST", f"/api/rejected/{urllib.parse.quote(jid, safe='')}/rescue", {}, timeout=120.0)
    if res is None:
        return {"ok": False, "error": "Ash Upwork Job Hunter desktop app must be running to rescue and analyze a rejected job."}
    return {"ok": True, "result": res}


# ==================== 9-10. Live Scanner Control ====================


@mcp.tool()
def trigger_job_scan(mode: str = "now") -> Dict[str, Any]:
    """Trigger an Upwork job scan immediately.

    Args:
        mode: 'now' (quick 10-min recurring scan) or 'backfill' (5-hour historical backfill).
    """
    m = (mode or "now").strip().lower()
    if m not in {"now", "backfill"}:
        return {"ok": False, "error": "mode must be 'now' or 'backfill'."}
    endpoint = "/api/scan/backfill" if m == "backfill" else "/api/scan/now"
    res = _gui_request("POST", endpoint, {}, timeout=20.0)
    if res is None:
        return {"ok": False, "error": "Ash Upwork Job Hunter desktop app is not running. Launch it first to scan Upwork."}
    return {"ok": True, "mode": m, "result": res}


@mcp.tool()
def control_scanner(action: str = "toggle") -> Dict[str, Any]:
    """Pause, resume, or toggle the 10-minute background Upwork scanner.

    Args:
        action: 'pause', 'resume', or 'toggle'.
    """
    act = (action or "toggle").strip().lower()
    if act not in {"pause", "resume", "toggle"}:
        return {"ok": False, "error": "action must be 'pause', 'resume', or 'toggle'."}

    state = _gui_request("GET", "/api/state", timeout=6.0)
    if state is None:
        return {"ok": False, "error": "Ash Upwork Job Hunter desktop app is not running."}

    currently_paused = bool((state.get("scheduler") or {}).get("paused", False))
    if act == "pause" and currently_paused:
        return {"ok": True, "paused": True, "message": "Scanner is already paused."}
    if act == "resume" and not currently_paused:
        return {"ok": True, "paused": False, "message": "Scanner is already running."}

    res = _gui_request("POST", "/api/scheduler/toggle", {}, timeout=10.0)
    return {"ok": True, "result": res}


# ==================== 11-12. Proposals Tracker ====================


@mcp.tool()
def list_proposals(
    status: str = "all",
    search: str = "",
    limit: int = 50,
) -> Dict[str, Any]:
    """List tracked Upwork proposals and their status (sent, viewed, messaged, hired, declined)."""
    clamped = max(1, min(int(limit), 150))
    st = (status or "all").strip().lower()
    qs = urllib.parse.urlencode({"status": st, "search": search or "", "limit": clamped})
    live = _gui_request("GET", f"/api/proposals?{qs}", timeout=10.0)
    if live is not None:
        rows = live.get("proposals") or []
        return {"mode": "live_gui", "total": len(rows), "proposals": rows[:clamped]}

    _ensure_headless_db()
    rows = db_list_proposals(status_filter=st, search=search or "", limit=clamped)
    return {"mode": "headless_db", "total": len(rows), "proposals": rows}


@mcp.tool()
def refresh_proposals() -> Dict[str, Any]:
    """Sync latest proposal statuses (Sent / Viewed / Messaged / Hired) from Upwork MCP right now (read-only)."""
    res = _gui_request("POST", "/api/proposals/refresh", {}, timeout=60.0)
    if res is None:
        return {"ok": False, "error": "Ash Upwork Job Hunter desktop app must be running with Upwork MCP connected."}
    return {"ok": True, "result": res}


# ==================== 13-15. Portfolio & Fix-and-Teach ====================


@mcp.tool()
def list_portfolio(niche: str = "", search: str = "") -> Dict[str, Any]:
    """Return verified portfolio items, learned Fix & Teach routing rules, and auto-collected past-work chat links."""
    _ensure_headless_db()
    items = list_portfolio_items(niche=niche or "", search=search or "", include_ai=True)
    rules = list_portfolio_rules(only_enabled=False)
    past_links = list_past_work_links(search=search or "", limit=50)
    return {
        "portfolio_items_count": len(items),
        "portfolio_items": items,
        "routing_rules_count": len(rules),
        "routing_rules": rules,
        "past_work_links_count": len(past_links),
        "past_work_links": past_links,
    }


@mcp.tool()
def add_portfolio_item(
    title: str,
    niche: str,
    url: str,
    item_type: str = "video",
    keywords: str = "",
    is_ai_video: bool = False,
    notes: str = "",
) -> Dict[str, Any]:
    """Add a verified portfolio item (folder, video, or channel). Items with is_ai_video=True are strictly blocked for non-AI jobs."""
    payload = {
        "title": title.strip(),
        "niche": niche.strip(),
        "url": url.strip(),
        "item_type": (item_type or "video").strip().lower(),
        "keywords": [k.strip() for k in (keywords or "").split(",") if k.strip()],
        "is_ai_video": bool(is_ai_video),
        "notes": notes.strip(),
    }
    if not payload["title"] or not payload["url"]:
        return {"ok": False, "error": "title and url are required."}

    live = _gui_request("POST", "/api/portfolio/items", payload, timeout=15.0)
    if live is not None:
        return {"ok": True, "mode": "live_gui", "item": live.get("item")}

    _ensure_headless_db()
    item = create_portfolio_item(
        title=payload["title"],
        niche=payload["niche"] or "General",
        url=payload["url"],
        item_type=payload["item_type"],
        keywords=payload["keywords"],
        is_ai_video=payload["is_ai_video"],
        notes=payload["notes"],
    )
    return {"ok": True, "mode": "headless_db", "item": item}


@mcp.tool()
def fix_job_portfolio(
    job_id: str,
    portfolio_item_ids: List[int],
    trigger_keywords: str = "",
    save_permanent_rule: bool = True,
    regenerate_letter: bool = True,
) -> Dict[str, Any]:
    """Run 'Wrong Portfolio? Fix & Teach' on a job to assign the right portfolio item(s), optionally save a permanent keyword routing rule, and update/regenerate the cover letter."""
    jid = (job_id or "").strip()
    if not jid or not portfolio_item_ids:
        return {"ok": False, "error": "job_id and at least one portfolio_item_id are required."}

    kw_list = [k.strip() for k in (trigger_keywords or "").split(",") if k.strip()]
    res = _gui_request(
        "POST",
        f"/api/jobs/{urllib.parse.quote(jid, safe='')}/fix-portfolio",
        {
            "portfolio_item_ids": [int(x) for x in portfolio_item_ids],
            "trigger_keywords": kw_list,
            "save_rule": bool(save_permanent_rule),
            "regenerate": bool(regenerate_letter),
        },
        timeout=90.0,
    )
    if res is None:
        return {"ok": False, "error": "Ash Upwork Job Hunter desktop app must be running to run Fix & Teach."}
    return {"ok": True, "result": res}


# ==================== 16-18. Training Center & Cloud Sync ====================


@mcp.tool()
def get_training_overview() -> Dict[str, Any]:
    """Return Training Center overview: Winning Proposals (Hired), Writing & Style Rules, Rules Learned from Chat, Niche Playbooks, and recent Learned Examples."""
    live = _gui_request("GET", "/api/training/overview", timeout=10.0)
    if live is not None:
        return {"mode": "live_gui", **live}

    _ensure_headless_db()
    return {
        "mode": "headless_db",
        "hired_jobs": list_hired_jobs(limit=50),
        "style_rules": list_style_rules(only_enabled=False),
        "chat_learned_rules": list_chat_learned_rules(only_enabled=False),
        "playbooks": list_niche_playbooks(only_enabled=False),
        "examples": list_training_examples(limit=30),
    }


@mcp.tool()
def add_style_rule(
    title: str,
    rule_text: str,
    category: str = "tone",
) -> Dict[str, Any]:
    """Add a reusable Writing & Style Rule to the Training Center so all future Gemini proposals follow it.

    Args:
        title: Short rule label (e.g. 'Never say I would love to').
        rule_text: Full actionable instruction for Gemini Stage 3.
        category: 'tone', 'wording', 'length', 'formatting', 'pricing', or 'forbidden'.
    """
    t = (title or "").strip()
    r = (rule_text or "").strip()
    c = (category or "tone").strip().lower()
    if not t or not r:
        return {"ok": False, "error": "title and rule_text are required."}

    live = _gui_request(
        "POST",
        "/api/training/style-rules",
        {"title": t, "category": c, "rule_text": r, "source": "antigravity_mcp"},
        timeout=15.0,
    )
    if live is not None:
        return {"ok": True, "mode": "live_gui", "rule": live.get("rule")}

    _ensure_headless_db()
    rule = create_style_rule(t, c, r, source="antigravity_mcp")
    return {"ok": True, "mode": "headless_db", "rule": rule}


@mcp.tool()
def sync_cloud_now() -> Dict[str, Any]:
    """Immediately push latest jobs, rejected jobs, proposals, and portfolio to the 24/7 Cloud Sync Hub (jobs.diginovatech.com) and pull any pending mobile actions."""
    res = _gui_request("POST", "/api/cloud/sync-now", {}, timeout=30.0)
    if res is None:
        return {"ok": False, "error": "Ash Upwork Job Hunter desktop app must be running to trigger Cloud Sync."}
    return {"ok": True, "result": res}


# ==================== Read-Only MCP Resources ====================


@mcp.resource("ashupwork://status")
def resource_status() -> str:
    return json.dumps(get_app_status(), indent=2, ensure_ascii=False)


@mcp.resource("ashupwork://jobs")
def resource_jobs() -> str:
    return json.dumps(list_jobs(limit=50), indent=2, ensure_ascii=False)


@mcp.resource("ashupwork://proposals")
def resource_proposals() -> str:
    return json.dumps(list_proposals(limit=50), indent=2, ensure_ascii=False)


@mcp.resource("ashupwork://portfolio")
def resource_portfolio() -> str:
    return json.dumps(list_portfolio(), indent=2, ensure_ascii=False)


def run_stdio_mcp_server() -> None:
    """Entry point for `python -m backend.mcp_server` and `AshUpworkJobHunter.exe --mcp`."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    run_stdio_mcp_server()
