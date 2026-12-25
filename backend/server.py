"""
Embedded FastAPI server running on 127.0.0.1:8000 inside the PyWebView desktop process.

Also ready for Cloudflare Tunnel remote mobile access:
  - Responsive frontend served at /
  - Optional Remote PIN lock middleware protecting remote sessions with HttpOnly cookie
  - Live SSE event stream (/api/events)
"""
from __future__ import annotations

import asyncio
import json
import secrets
import webbrowser
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.config_manager import (
    DEFAULT_MODELS,
    McpConfig,
    OFFICIAL_UPWORK_MCP_URL,
    hash_pin,
    load_config,
    save_config,
    verify_pin,
)
from backend.database import (
    add_cover_letter_chat_message,
    create_chat_learned_rule,
    create_portfolio_item,
    create_portfolio_rule,
    create_style_rule,
    create_training_example,
    delete_chat_learned_rule,
    delete_hired_job,
    delete_niche_playbook,
    delete_past_work_link,
    delete_portfolio_item,
    delete_portfolio_rule,
    delete_proposal,
    delete_style_rule,
    delete_training_example,
    delete_voice_snippet,
    get_chat_counts_map,
    get_cover_letter_chat_message,
    get_job_by_id,
    get_job_category_counts,
    get_portfolio_item,
    get_proposal,
    get_usage_summary,
    init_db,
    list_chat_learned_rules,
    list_cover_letter_chat,
    list_hired_jobs,
    list_jobs,
    list_niche_playbooks,
    list_past_work_links,
    list_portfolio_items,
    list_portfolio_rules,
    list_proposals,
    list_rejected_jobs,
    list_style_rules,
    list_training_examples,
    list_voice_snippets,
    mark_chat_message_applied,
    toggle_chat_learned_rule,
    toggle_portfolio_rule,
    update_job_content,
    update_job_status,
    update_past_work_link,
    update_portfolio_item,
    update_style_rule,
    update_training_example,
    upsert_hired_job,
    upsert_niche_playbook,
    upsert_proposal,
)
from backend.filters import strip_em_dashes
from backend.gemini_service import (
    analyze_job_with_gemini,
    chat_refine_cover_letter,
    summarize_edit_with_gemini,
    test_gemini_connection,
)
from backend.antigravity_mcp_installer import (
    get_mcp_status as get_antigravity_mcp_status,
    install_mcp_connector as install_antigravity_mcp,
    test_mcp_stdio_handshake as test_antigravity_mcp_handshake,
    uninstall_mcp_connector as uninstall_antigravity_mcp,
)
from backend.mcp_discovery import auto_discover_upwork_mcp, parse_manual_mcp_json
from backend.mcp_wizard import McpSetupWizard, diagnose_mcp_environment
from backend.notifications import (
    play_notification_sound,
    register_in_app_notifier,
    sanitize_ntfy_topic,
    send_test_ntfy_push,
    send_test_windows_notification,
)
from backend.paths import get_assets_dir, get_frontend_dir, get_user_data_dir
from backend.scheduler import ScanOrchestrator
from backend.sync_service import Phase2SyncService
from backend.cloud_sync import CloudSyncManager
from backend.training_engine import (
    extract_urls_from_text,
    infer_job_keywords,
    refresh_training_index,
    replace_links_in_cover_letter,
)
from backend.updater_bridge import (
    check_for_app_updates,
    find_app_update_helper_exe,
    get_node_environment,
    launch_app_update_helper,
    launch_nodejs_installer,
)
from backend.upwork_client import (
    UpworkMcpManager,
    has_cached_mcp_remote_auth,
    load_cached_mcp_tool_map,
)
from version import APP_NAME, APP_SUBTITLE, APP_VERSION, GITHUB_REPO

# ---------------- SSE Event Hub ----------------

_SSE_SUBSCRIBERS: set[asyncio.Queue[str]] = set()
_MAIN_LOOP: Optional[asyncio.AbstractEventLoop] = None
_VALID_PIN_TOKENS: set[str] = set()
_FOCUS_WINDOW_HANDLER: Optional[Any] = None
PIN_COOKIE_NAME = "nova_hunter_pin_session"


def register_focus_window_handler(fn: Any) -> None:
    """Register callback from desktop_app.py to bring the PyWebView window to the foreground."""
    global _FOCUS_WINDOW_HANDLER
    _FOCUS_WINDOW_HANDLER = fn


def broadcast_event(event_type: str, payload: dict[str, Any]) -> None:
    msg = f"event: {event_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
    loop = _MAIN_LOOP
    if not loop or loop.is_closed():
        return

    def _enqueue() -> None:
        dead = []
        for q in list(_SSE_SUBSCRIBERS):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                dead.append(q)
        for q in dead:
            _SSE_SUBSCRIBERS.discard(q)

    loop.call_soon_threadsafe(_enqueue)


mcp_manager = UpworkMcpManager(on_status_change=lambda st: broadcast_event("mcp_status", st))
mcp_wizard = McpSetupWizard(mcp_manager=mcp_manager, broadcast_event=broadcast_event)
cloud_sync_manager = CloudSyncManager(broadcast_event=broadcast_event)
sync_service = Phase2SyncService(
    mcp_manager=mcp_manager,
    broadcast_event=broadcast_event,
    cloud_sync=cloud_sync_manager,
)
orchestrator = ScanOrchestrator(
    mcp_manager=mcp_manager,
    broadcast_event=broadcast_event,
    sync_service=sync_service,
    cloud_sync=cloud_sync_manager,
)
def _provide_pc_cloud_status() -> dict[str, Any]:
    sch = orchestrator.get_scheduler_state()
    usage = get_usage_summary()
    return {
        "scanner_paused": bool(sch.get("paused")),
        "scan_in_progress": bool(sch.get("is_scanning")),
        "next_scan_at": str(sch.get("next_run_utc") or ""),
        "today_api_cost": float(usage.get("today_cost_usd") or 0.0),
    }


def _handle_remote_scanner_control(action_type: str, payload: dict[str, Any]) -> None:
    if action_type == "pause_scanner":
        orchestrator.set_paused(True, notify_cloud=False)
    elif action_type == "resume_scanner":
        paused_mins = orchestrator.get_paused_minutes()
        orchestrator.set_paused(False, notify_cloud=False)
        if payload.get("run_immediately", True) and not orchestrator.get_scheduler_state().get("is_scanning"):
            mode = "backfill" if paused_mins >= 60.0 else "manual"
            asyncio.create_task(orchestrator.run_scan(mode=mode))
    elif action_type in ("scan_now", "request_scan"):
        if not orchestrator.get_scheduler_state().get("is_scanning"):
            asyncio.create_task(orchestrator.run_scan(mode="manual"))


cloud_sync_manager.set_status_provider(_provide_pc_cloud_status)
cloud_sync_manager.set_scanner_control_callback(_handle_remote_scanner_control)
cloud_sync_manager.set_request_scan_callback(
    lambda: asyncio.create_task(orchestrator.run_scan(mode="manual"))
)
cloud_sync_manager.set_rescue_job_callback(
    lambda jid: orchestrator.rescue_rejected_job(jid, trigger_source="mobile")
)
register_in_app_notifier(lambda payload: broadcast_event("desktop_notification", payload))
_CONNECT_TASK: Optional[asyncio.Task[Any]] = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _MAIN_LOOP
    _MAIN_LOOP = asyncio.get_running_loop()
    init_db()
    orchestrator.start()
    # Auto-register with shared Cloud Hub on first run & push initial snapshot
    asyncio.create_task(_startup_cloud_sync())
    # Silently reconnect on launch ONLY if mcp-remote already has cached auth or custom stdio is set
    cfg = load_config()
    if (cfg.mcp.transport == "mcp_remote" and has_cached_mcp_remote_auth()) or (
        cfg.mcp.transport == "stdio" and cfg.mcp.command
    ):
        asyncio.create_task(_silent_startup_connect())
    yield
    orchestrator.stop()
    await mcp_manager.disconnect()


async def _startup_cloud_sync() -> None:
    try:
        await cloud_sync_manager.ensure_registered()
        await cloud_sync_manager.sync_now(full_snapshot=True)
    except Exception:
        pass


async def _silent_startup_connect() -> None:
    try:
        await mcp_manager.connect()
    except Exception:
        pass


app = FastAPI(title=APP_NAME, lifespan=lifespan)


# ---------------- Remote PIN Security Middleware ----------------

def _is_remote_request(request: Request) -> bool:
    headers = request.headers
    if headers.get("cf-connecting-ip") or headers.get("x-forwarded-for") or headers.get("x-forwarded-host"):
        return True
    host = (headers.get("host") or "").split(":")[0].lower()
    if host and host not in ("127.0.0.1", "localhost", "::1"):
        return True
    client_host = request.client.host if request.client else "127.0.0.1"
    return client_host not in ("127.0.0.1", "::1", "localhost")


def _pin_required_for_request(request: Request) -> bool:
    cfg = load_config()
    if not cfg.remote_pin_enabled or not cfg.remote_pin_hash:
        return False
    if cfg.lock_local_window:
        return True
    return _is_remote_request(request)


def _is_pin_unlocked(request: Request) -> bool:
    if not _pin_required_for_request(request):
        return True
    token = request.cookies.get(PIN_COOKIE_NAME)
    return bool(token and token in _VALID_PIN_TOKENS)


@app.middleware("http")
async def remote_pin_middleware(request: Request, call_next):
    path = request.url.path
    public_prefixes = (
        "/api/auth/",
        "/api/health",
        "/api/desktop/focus",
        "/static/",
        "/assets/",
    )
    if path == "/" or any(path.startswith(p) for p in public_prefixes):
        return await call_next(request)

    if path.startswith("/api/") and not _is_pin_unlocked(request):
        return JSONResponse(
            status_code=401,
            content={"detail": "PIN required", "pin_locked": True},
        )
    return await call_next(request)


# ---------------- Request Models ----------------

class GeminiSettingsPayload(BaseModel):
    api_key: Optional[str] = None
    model: str = "gemini-2.5-flash"


class GeminiTestPayload(BaseModel):
    api_key: Optional[str] = None
    model: Optional[str] = None


class PreferencesPayload(BaseModel):
    windows_notifications_enabled: Optional[bool] = None
    sound_enabled: Optional[bool] = None
    ntfy_topic: Optional[str] = None
    minimize_to_tray: Optional[bool] = None
    scan_interval_minutes: Optional[int] = None
    theme: Optional[str] = None


class NtfyTestPayload(BaseModel):
    ntfy_topic: Optional[str] = None


class PinSettingsPayload(BaseModel):
    enabled: bool
    pin: Optional[str] = None
    lock_local_window: bool = False


class UnlockPayload(BaseModel):
    pin: str


class ManualMcpJsonPayload(BaseModel):
    raw_json: str


class McpWizardStartPayload(BaseModel):
    repair_mode: bool = False
    clear_auth: bool = False


class SelectAccountPayload(BaseModel):
    org_uid: str


class JobPatchPayload(BaseModel):
    status: Optional[str] = None
    cover_letter: Optional[str] = None
    screening_answers: Optional[list[str]] = None


class RegeneratePayload(BaseModel):
    custom_note: str = ""


class ChatSendPayload(BaseModel):
    message: str
    current_cover_letter: Optional[str] = None


class ChatRuleTogglePayload(BaseModel):
    enabled: bool


class OpenUrlPayload(BaseModel):
    url: str


class PortfolioItemCreatePayload(BaseModel):
    title: str
    niche: str = "General"
    url: str
    item_type: str = "folder"
    keywords: str = ""
    is_ai_video: bool = False
    notes: str = ""


class PortfolioItemPatchPayload(BaseModel):
    title: Optional[str] = None
    niche: Optional[str] = None
    url: Optional[str] = None
    item_type: Optional[str] = None
    keywords: Optional[str] = None
    is_ai_video: Optional[bool] = None
    notes: Optional[str] = None


class PortfolioRuleCreatePayload(BaseModel):
    niche: str = ""
    keywords: str = ""
    portfolio_item_ids: list[int]
    note: str = ""


class PortfolioRuleTogglePayload(BaseModel):
    enabled: bool


class FixPortfolioPayload(BaseModel):
    portfolio_item_ids: list[int] = []
    new_item: Optional[PortfolioItemCreatePayload] = None
    niche: str = ""
    keywords: str = ""
    note: str = ""
    action_mode: str = "replace"  # replace | regenerate


class SaveAndTrainPayload(BaseModel):
    cover_letter: str
    niche: str = ""
    job_keywords: str = ""
    change_summary: str = ""
    summarize_with_ai: bool = True


class TrainingExamplePatchPayload(BaseModel):
    job_title: Optional[str] = None
    niche: Optional[str] = None
    job_keywords: Optional[str] = None
    user_final_letter: Optional[str] = None
    change_summary: Optional[str] = None


class StyleRuleCreatePayload(BaseModel):
    title: str
    category: str = "tone"
    rule_text: str
    source: str = "user"


class StyleRulePatchPayload(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    rule_text: Optional[str] = None
    enabled: Optional[bool] = None


class PlaybookUpsertPayload(BaseModel):
    id: Optional[int] = None
    niche: str
    title: str
    keywords: str = ""
    instructions: str
    enabled: bool = True


class ProposalPatchPayload(BaseModel):
    status: Optional[str] = None
    client_viewed: Optional[bool] = None
    cover_letter_sent: Optional[str] = None
    portfolio_used: Optional[str] = None


class HiredJobCreatePayload(BaseModel):
    contract_id: Optional[str] = None
    job_id: str = ""
    job_title: str
    niche: str = ""
    keywords: str = ""
    client_name: str = ""
    client_country: str = ""
    budget_or_rate: str = ""
    cover_letter_sent: str = ""
    portfolio_links_used: str = ""
    hired_at: str = ""


class PastWorkLinkPatchPayload(BaseModel):
    title: Optional[str] = None
    job_title: Optional[str] = None
    client_name: Optional[str] = None
    niche: Optional[str] = None
    keywords: Optional[str] = None
    context_snippet: Optional[str] = None
    is_ai_video: Optional[bool] = None
    enabled: Optional[bool] = None


# ---------------- Health & Auth Endpoints ----------------

@app.get("/api/health")
async def health():
    return {"ok": True, "app": APP_NAME, "version": APP_VERSION}


@app.get("/api/auth/status")
async def auth_status(request: Request):
    cfg = load_config()
    return {
        "pin_enabled": bool(cfg.remote_pin_enabled and cfg.remote_pin_hash),
        "pin_required": _pin_required_for_request(request),
        "unlocked": _is_pin_unlocked(request),
        "is_remote": _is_remote_request(request),
    }


@app.post("/api/auth/unlock")
async def auth_unlock(body: UnlockPayload, response: Response):
    cfg = load_config()
    if not cfg.remote_pin_enabled or not cfg.remote_pin_hash:
        return {"unlocked": True}
    if not verify_pin(body.pin.strip(), cfg.remote_pin_hash, cfg.remote_pin_salt):
        raise HTTPException(status_code=403, detail="Incorrect PIN.")
    token = secrets.token_urlsafe(32)
    _VALID_PIN_TOKENS.add(token)
    response.set_cookie(
        key=PIN_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return {"unlocked": True}


@app.post("/api/auth/lock")
async def auth_lock(request: Request, response: Response):
    token = request.cookies.get(PIN_COOKIE_NAME)
    if token:
        _VALID_PIN_TOKENS.discard(token)
    response.delete_cookie(PIN_COOKIE_NAME)
    return {"unlocked": False}


# ---------------- State & Live SSE Stream ----------------

@app.get("/api/state")
async def get_state():
    cfg = load_config()
    return {
        "app_name": APP_NAME,
        "app_subtitle": APP_SUBTITLE,
        "app_version": APP_VERSION,
        "github_repo": GITHUB_REPO,
        "environment": get_node_environment(),
        "app_update_helper_installed": find_app_update_helper_exe() is not None,
        "has_gemini_key": bool((cfg.gemini_api_key or "").strip()),
        "gemini_model": cfg.gemini_model,
        "available_models": DEFAULT_MODELS,
        "mcp": mcp_manager.get_status(),
        "mcp_config": cfg.mcp.model_dump(),
        "scheduler": orchestrator.get_scheduler_state(),
        "sync_state": sync_service.get_sync_state(),
        "cloud_sync": cloud_sync_manager.get_status(),
        "usage": get_usage_summary(),
        "preferences": {
            "windows_notifications_enabled": cfg.windows_notifications_enabled,
            "sound_enabled": cfg.sound_enabled,
            "ntfy_topic": cfg.ntfy_topic,
            "minimize_to_tray": cfg.minimize_to_tray,
            "scan_interval_minutes": cfg.scan_interval_minutes,
            "theme": cfg.theme,
            "remote_pin_enabled": cfg.remote_pin_enabled,
            "lock_local_window": cfg.lock_local_window,
        },
        "data_dir": str(get_user_data_dir()),
        "org_uid": cfg.mcp.org_uid,
        "org_name": cfg.mcp.org_name,
    }


@app.get("/api/events")
async def sse_events(request: Request):
    queue: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
    _SSE_SUBSCRIBERS.add(queue)

    async def event_stream():
        try:
            yield f"event: hello\ndata: {json.dumps({'ok': True})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            _SSE_SUBSCRIBERS.discard(queue)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# ---------------- Jobs & Rejected Audit Endpoints ----------------

@app.get("/api/jobs")
async def api_list_jobs(
    tab: str = Query("feed", pattern="^(feed|saved_applied|all|new|saved|applied|dismissed)$"),
    q: str = Query(""),
    category: str = Query(""),
):
    jobs = list_jobs(status_filter=tab, search=q, category=category)
    chat_counts = get_chat_counts_map()
    for j in jobs:
        j["chat_count"] = chat_counts.get(j["job_id"], 0)
    return {
        "jobs": jobs,
        "category_counts": get_job_category_counts(status_filter=tab),
        "usage": get_usage_summary(),
    }


@app.post("/api/jobs/{job_id}/refresh-description")
async def api_refresh_job_description(job_id: str):
    try:
        return await orchestrator.repair_truncated_job_description(job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/jobs/{job_id}")
async def api_get_job(job_id: str):
    job = get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.patch("/api/jobs/{job_id}")
async def api_patch_job(job_id: str, body: JobPatchPayload):
    existing = get_job_by_id(job_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Job not found")
    updated = existing
    if body.status is not None:
        if body.status not in ("new", "saved", "applied", "dismissed"):
            raise HTTPException(status_code=400, detail="Invalid job status")
        updated = update_job_status(job_id, body.status) or updated
        if body.status == "applied":
            letter_sent = (body.cover_letter or updated.get("cover_letter") or "").strip()
            urls_used = "\n".join(extract_urls_from_text(letter_sent))
            upsert_proposal(
                {
                    "proposal_id": f"local_{updated['job_id']}",
                    "job_id": updated["job_id"],
                    "job_title": updated.get("title") or "Applied Job",
                    "status": "sent",
                    "cover_letter_sent": letter_sent,
                    "portfolio_used": urls_used,
                    "client_name": updated.get("client_name") or "",
                    "budget_or_rate": updated.get("budget_text") or "",
                    "source": "local",
                }
            )
    if body.cover_letter is not None or body.screening_answers is not None:
        cleaned_cl = strip_em_dashes(body.cover_letter) if body.cover_letter is not None else None
        cleaned_sa = (
            [strip_em_dashes(a) for a in body.screening_answers]
            if body.screening_answers is not None
            else None
        )
        updated = (
            update_job_content(job_id, cover_letter=cleaned_cl, screening_answers=cleaned_sa)
            or updated
        )
    broadcast_event("job_updated", {"job": updated, "usage": get_usage_summary()})
    cloud_sync_manager.trigger_push_async(full_snapshot=True)
    return updated


@app.post("/api/jobs/{job_id}/regenerate")
async def api_regenerate_job(job_id: str, body: RegeneratePayload):
    job = get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    try:
        analysis, usage = await asyncio.to_thread(
            analyze_job_with_gemini,
            job,
            None,
            None,
            body.custom_note,
            "regenerate",
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    updated = update_job_content(
        job_id,
        cover_letter=analysis.cover_letter,
        screening_answers=analysis.screening_answers,
        bangla_summary_bullets=analysis.bangla_summary_bullets or job.get("bangla_summary_bullets"),
        portfolio_note=analysis.portfolio_note or job.get("portfolio_note"),
        ai_warnings=analysis.extra_warning_flags or job.get("ai_warnings"),
        gemini_model=usage["model"],
        prompt_tokens=usage["prompt_tokens"],
        output_tokens=usage["output_tokens"],
        cached_tokens=usage["cached_tokens"],
        estimated_cost_usd=usage["cost_usd"],
    )
    usage_summary = get_usage_summary()
    broadcast_event("job_updated", {"job": updated, "usage": usage_summary})
    cloud_sync_manager.trigger_push_async(full_snapshot=True)
    return {"job": updated, "usage": usage_summary}


# ---------------- Multi-Turn Cover Letter AI Chat Endpoints ----------------

@app.get("/api/jobs/{job_id}/chat")
async def api_get_job_chat(job_id: str):
    job = get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    msgs = list_cover_letter_chat(job_id)
    return {"job_id": job["job_id"], "messages": msgs, "count": len(msgs)}


@app.post("/api/jobs/{job_id}/chat")
async def api_send_job_chat(job_id: str, body: ChatSendPayload):
    job = get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    user_msg = (body.message or "").strip()
    if not user_msg:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    prior_history = list_cover_letter_chat(job_id)
    saved_user_msg = add_cover_letter_chat_message(job_id, "user", user_msg)

    try:
        chat_resp, usage = await asyncio.to_thread(
            chat_refine_cover_letter,
            job,
            prior_history,
            user_msg,
            body.current_cover_letter if body.current_cover_letter is not None else (job.get("cover_letter") or ""),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    saved_rules: list[dict[str, Any]] = []
    rule_ids: list[int] = []
    for lr in chat_resp.learned_rules:
        r = create_chat_learned_rule(
            niche=lr.niche,
            rule_text=lr.rule,
            source_job_id=job["job_id"],
            source_instruction=user_msg,
        )
        if r and r.get("id"):
            saved_rules.append(r)
            rule_ids.append(int(r["id"]))

    saved_ai_msg = add_cover_letter_chat_message(
        job_id=job["job_id"],
        role="assistant",
        message=chat_resp.assistant_reply,
        proposed_letter=chat_resp.updated_cover_letter or "",
        learned_rule_ids=rule_ids,
    )
    usage_summary = get_usage_summary()
    if saved_rules:
        refresh_training_index()
        broadcast_event("chat_rules_updated", {"rules": saved_rules, "usage": usage_summary})

    return {
        "user_message": saved_user_msg,
        "assistant_message": saved_ai_msg,
        "learned_rules": saved_rules,
        "usage": usage_summary,
    }


@app.post("/api/jobs/{job_id}/chat/{msg_id}/apply")
async def api_apply_job_chat_draft(job_id: str, msg_id: int):
    job = get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    msg = get_cover_letter_chat_message(msg_id)
    if not msg or msg.get("job_id") != job["job_id"]:
        raise HTTPException(status_code=404, detail="Chat message not found")
    proposed = strip_em_dashes(str(msg.get("proposed_letter") or "")).strip()
    if not proposed:
        raise HTTPException(status_code=400, detail="This message does not contain a proposed cover letter.")

    original_letter = (job.get("cover_letter") or job.get("original_cover_letter") or "").strip()

    # Find the immediately preceding user instruction to capture rich training feedback
    all_msgs = list_cover_letter_chat(job["job_id"])
    user_feedback = ""
    for m in all_msgs:
        if int(m["id"]) >= int(msg_id):
            break
        if m.get("role") == "user":
            user_feedback = str(m.get("message") or "").strip()

    updated_job = update_job_content(job["job_id"], cover_letter=proposed) or job
    applied_msg = mark_chat_message_applied(msg_id, job["job_id"])

    niche = (job.get("niche") or "General").strip() or "General"
    keywords = infer_job_keywords(job)
    portfolio_used = ", ".join(extract_urls_from_text(proposed))
    change_summary = (
        f"AI Chat refinement: {user_feedback[:180]}"
        if user_feedback
        else "Refined via AI Chat"
    )
    example = create_training_example(
        job_id=job["job_id"],
        job_title=job.get("title", ""),
        niche=niche,
        job_keywords=keywords,
        original_ai_draft=original_letter,
        user_final_letter=proposed,
        portfolio_used=portfolio_used,
        change_summary=change_summary,
    )
    index_stats = refresh_training_index()
    usage_summary = get_usage_summary()
    broadcast_event("job_updated", {"job": updated_job, "usage": usage_summary})
    cloud_sync_manager.trigger_push_async(full_snapshot=True)
    return {
        "ok": True,
        "job": updated_job,
        "message": applied_msg,
        "example": example,
        "index_stats": index_stats,
        "usage": usage_summary,
    }


@app.get("/api/training/rules")
async def api_list_chat_learned_rules(q: str = Query("")):
    return {"rules": list_chat_learned_rules(search=q), "usage": get_usage_summary()}


@app.patch("/api/training/rules/{rule_id}")
async def api_toggle_chat_learned_rule(rule_id: int, body: ChatRuleTogglePayload):
    updated = toggle_chat_learned_rule(rule_id, body.enabled)
    if not updated:
        raise HTTPException(status_code=404, detail="Rule not found")
    refresh_training_index()
    return {"rule": updated, "usage": get_usage_summary()}


@app.delete("/api/training/rules/{rule_id}")
async def api_delete_chat_learned_rule(rule_id: int):
    if not delete_chat_learned_rule(rule_id):
        raise HTTPException(status_code=404, detail="Rule not found")
    refresh_training_index()
    return {"deleted": True, "usage": get_usage_summary()}


@app.get("/api/rejected")
async def api_list_rejected(
    stage: str = Query("all", pattern="^(all|local_stage1|gemini_stage3)$"),
    q: str = Query(""),
):
    return {"rejected": list_rejected_jobs(stage=stage, search=q)}


@app.post("/api/rejected/{job_id}/rescue")
async def api_rescue_rejected_job(job_id: str):
    try:
        saved = await orchestrator.rescue_rejected_job(job_id, trigger_source="desktop")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Rescue failed: {exc}") from exc
    return {"ok": True, "job": saved, "usage": get_usage_summary()}


# ---------------- Scan & Scheduler Controls ----------------

@app.post("/api/scan/now")
async def api_scan_now():
    asyncio.create_task(orchestrator.run_scan(mode="manual"))
    return {"started": True, "mode": "manual"}


@app.post("/api/scan/backfill")
async def api_scan_backfill():
    asyncio.create_task(orchestrator.run_scan(mode="backfill"))
    return {"started": True, "mode": "backfill"}


@app.post("/api/scan/demo")
async def api_scan_demo():
    result = await orchestrator.run_scan(mode="demo")
    return result


@app.post("/api/scheduler/toggle")
async def api_scheduler_toggle():
    cfg = load_config()
    new_state = orchestrator.set_paused(not cfg.scheduler_paused)
    return new_state


# ---------------- One-Click Upwork MCP (`mcp-remote`) & Account Switching ----------------

@app.post("/api/mcp/connect")
async def api_mcp_connect():
    """
    1-Click Official Upwork Sign-In via `mcp-remote` (or configured Advanced MCP).
    Launches connection asynchronously so interactive Upwork browser login never times out
    the HTTP request, while pushing real-time status & discovered accounts over SSE.
    """
    global _CONNECT_TASK
    if _CONNECT_TASK and not _CONNECT_TASK.done():
        return mcp_manager.get_status()

    _CONNECT_TASK = asyncio.create_task(mcp_manager.connect())
    # Give fast cached connections a brief moment to complete before returning
    try:
        return await asyncio.wait_for(asyncio.shield(_CONNECT_TASK), timeout=1.5)
    except asyncio.TimeoutError:
        return mcp_manager.get_status()


@app.post("/api/mcp/disconnect")
async def api_mcp_disconnect():
    global _CONNECT_TASK
    if _CONNECT_TASK and not _CONNECT_TASK.done():
        _CONNECT_TASK.cancel()
    return await mcp_manager.disconnect()


@app.post("/api/mcp/sign-out")
async def api_mcp_sign_out():
    """Sign out of Upwork and delete ~/.mcp-auth cache so user can switch accounts."""
    global _CONNECT_TASK
    if _CONNECT_TASK and not _CONNECT_TASK.done():
        _CONNECT_TASK.cancel()
    return await mcp_manager.sign_out_and_clear_auth()


@app.get("/api/mcp/wizard/diagnose")
async def api_mcp_wizard_diagnose():
    return await asyncio.to_thread(diagnose_mcp_environment, mcp_manager)


@app.get("/api/mcp/wizard/status")
async def api_mcp_wizard_status():
    return mcp_wizard.get_state()


@app.post("/api/mcp/wizard/start")
async def api_mcp_wizard_start(body: McpWizardStartPayload):
    return await mcp_wizard.start(repair_mode=body.repair_mode, clear_auth=body.clear_auth)


@app.post("/api/mcp/wizard/cancel")
async def api_mcp_wizard_cancel():
    return await mcp_wizard.cancel()


@app.post("/api/mcp/accounts/select")
async def api_select_account(body: SelectAccountPayload):
    try:
        return mcp_manager.select_account(body.org_uid)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/mcp/accounts/refresh")
async def api_refresh_accounts():
    try:
        return await mcp_manager.refresh_accounts()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/mcp/use-official")
async def api_mcp_use_official():
    cfg = load_config()
    cfg.mcp = McpConfig(
        transport="mcp_remote",
        server_name="upwork-official",
        url=OFFICIAL_UPWORK_MCP_URL,
        source_path="Official Upwork Sign-In (mcp-remote)",
        org_uid=cfg.mcp.org_uid,
        org_name=cfg.mcp.org_name,
        org_role=cfg.mcp.org_role,
        accounts=cfg.mcp.accounts,
    )
    save_config(cfg)
    return {"saved": True, "mcp_config": cfg.mcp.model_dump()}


@app.post("/api/mcp/auto-detect")
async def api_mcp_auto_detect():
    result = auto_discover_upwork_mcp()
    cfg = load_config()
    detected_cfg = McpConfig.model_validate(result["config"])
    detected_cfg.org_uid = cfg.mcp.org_uid
    detected_cfg.org_name = cfg.mcp.org_name
    detected_cfg.org_role = cfg.mcp.org_role
    detected_cfg.accounts = cfg.mcp.accounts
    cfg.mcp = detected_cfg
    save_config(cfg)
    result["saved"] = True
    result["config"] = cfg.mcp.model_dump()
    return result


@app.post("/api/mcp/save-json")
async def api_mcp_save_json(body: ManualMcpJsonPayload):
    try:
        parsed = parse_manual_mcp_json(body.raw_json)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    cfg = load_config()
    # Keep existing discovered accounts unless JSON explicitly supplied them
    if not parsed.accounts and cfg.mcp.accounts:
        parsed.accounts = cfg.mcp.accounts
    if not parsed.org_uid and cfg.mcp.org_uid:
        parsed.org_uid = cfg.mcp.org_uid
        parsed.org_name = cfg.mcp.org_name
        parsed.org_role = cfg.mcp.org_role
    cfg.mcp = parsed
    save_config(cfg)
    return {"saved": True, "mcp_config": cfg.mcp.model_dump()}


# ---------------- Settings Endpoints ----------------

@app.get("/api/settings")
async def api_get_settings():
    cfg = load_config()
    key = cfg.gemini_api_key or ""
    masked = ""
    if key:
        masked = f"{key[:6]}...{key[-4:]}" if len(key) > 12 else "••••••••"
    return {
        "has_gemini_key": bool(key),
        "gemini_api_key_masked": masked,
        "gemini_model": cfg.gemini_model,
        "available_models": DEFAULT_MODELS,
        "mcp_config": cfg.mcp.model_dump(),
        "mcp_status": mcp_manager.get_status(),
        "windows_notifications_enabled": cfg.windows_notifications_enabled,
        "sound_enabled": cfg.sound_enabled,
        "ntfy_topic": cfg.ntfy_topic,
        "minimize_to_tray": cfg.minimize_to_tray,
        "scan_interval_minutes": cfg.scan_interval_minutes,
        "theme": cfg.theme,
        "remote_pin_enabled": cfg.remote_pin_enabled,
        "lock_local_window": cfg.lock_local_window,
        "data_dir": str(get_user_data_dir()),
    }


@app.post("/api/settings/gemini")
async def api_save_gemini(body: GeminiSettingsPayload):
    cfg = load_config()
    if body.api_key is not None and body.api_key.strip():
        cfg.gemini_api_key = body.api_key.strip()
    if body.model and body.model.strip():
        cfg.gemini_model = body.model.strip()
    save_config(cfg)
    return {
        "saved": True,
        "has_gemini_key": bool(cfg.gemini_api_key),
        "gemini_model": cfg.gemini_model,
    }


@app.post("/api/settings/gemini/test")
async def api_test_gemini(body: GeminiTestPayload):
    cfg = load_config()
    key = (body.api_key or "").strip() or cfg.gemini_api_key
    model = (body.model or "").strip() or cfg.gemini_model
    try:
        res = await asyncio.to_thread(test_gemini_connection, key, model)
        res["usage"] = get_usage_summary()
        return res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Gemini connection failed: {exc}")


@app.post("/api/settings/preferences")
async def api_save_preferences(body: PreferencesPayload):
    cfg = load_config()
    if body.windows_notifications_enabled is not None:
        cfg.windows_notifications_enabled = body.windows_notifications_enabled
    if body.sound_enabled is not None:
        cfg.sound_enabled = body.sound_enabled
    if body.ntfy_topic is not None:
        cfg.ntfy_topic = sanitize_ntfy_topic(body.ntfy_topic)
    if body.minimize_to_tray is not None:
        cfg.minimize_to_tray = body.minimize_to_tray
    if body.scan_interval_minutes is not None:
        cfg.scan_interval_minutes = max(1, min(120, int(body.scan_interval_minutes)))
    if body.theme in ("light", "dark"):
        cfg.theme = body.theme
    save_config(cfg)
    return {
        "saved": True,
        "windows_notifications_enabled": cfg.windows_notifications_enabled,
        "sound_enabled": cfg.sound_enabled,
        "ntfy_topic": cfg.ntfy_topic,
        "minimize_to_tray": cfg.minimize_to_tray,
        "scan_interval_minutes": cfg.scan_interval_minutes,
        "theme": cfg.theme,
    }


@app.post("/api/notifications/test")
async def api_test_windows_notification():
    return await asyncio.to_thread(send_test_windows_notification)


@app.post("/api/notifications/test-ntfy")
async def api_test_ntfy(body: NtfyTestPayload):
    return send_test_ntfy_push(body.ntfy_topic or "")


@app.post("/api/notifications/play-sound")
async def api_play_notification_sound():
    played = play_notification_sound(force=True)
    return {"played": played}


@app.api_route("/api/desktop/focus", methods=["GET", "POST"])
async def api_desktop_focus(
    request: Request,
    job_id: str = Query(""),
    tab: str = Query("feed"),
):
    if _is_remote_request(request):
        raise HTTPException(status_code=403, detail="Local desktop only")
    if _FOCUS_WINDOW_HANDLER is not None:
        try:
            _FOCUS_WINDOW_HANDLER()
        except Exception:
            pass
    broadcast_event("focus_job", {"job_id": job_id.strip(), "tab": (tab or "feed").strip()})
    return {"focused": True, "job_id": job_id.strip(), "tab": (tab or "feed").strip()}


@app.post("/api/settings/pin")
async def api_save_pin(body: PinSettingsPayload):
    cfg = load_config()
    cfg.remote_pin_enabled = body.enabled
    cfg.lock_local_window = body.lock_local_window
    if body.enabled:
        if body.pin and body.pin.strip():
            if len(body.pin.strip()) < 4:
                raise HTTPException(status_code=400, detail="PIN must be at least 4 characters.")
            h, s = hash_pin(body.pin.strip())
            cfg.remote_pin_hash = h
            cfg.remote_pin_salt = s
        elif not cfg.remote_pin_hash:
            raise HTTPException(status_code=400, detail="Please enter a PIN to enable Remote PIN lock.")
    else:
        _VALID_PIN_TOKENS.clear()
    save_config(cfg)
    return {
        "saved": True,
        "remote_pin_enabled": cfg.remote_pin_enabled,
        "lock_local_window": cfg.lock_local_window,
    }


@app.post("/api/open-url")
async def api_open_url(body: OpenUrlPayload, request: Request):
    url = (body.url or "").strip()
    if not (url.startswith("https://") or url.startswith("http://")):
        raise HTTPException(status_code=400, detail="Invalid URL")
    if not _is_remote_request(request):
        webbrowser.open(url)
        return {"opened": "desktop_browser", "url": url}
    return {"opened": "remote_client", "url": url}


# ---------------- System Environment & Updates ----------------

@app.get("/api/system/environment")
async def api_system_environment():
    return {
        "app_version": APP_VERSION,
        "environment": get_node_environment(),
        "app_update_helper_installed": find_app_update_helper_exe() is not None,
    }


@app.post("/api/system/install-nodejs")
async def api_install_nodejs():
    return launch_nodejs_installer()


@app.get("/api/updates/check")
async def api_check_updates():
    return await asyncio.to_thread(check_for_app_updates)


@app.post("/api/updates/launch-helper")
async def api_launch_update_helper():
    return launch_app_update_helper()


# ---------------- Portfolio Manager & "Fix & Teach" Endpoints ----------------

@app.get("/api/portfolio/items")
async def api_list_portfolio_items(niche: str = Query("all"), q: str = Query("")):
    items = list_portfolio_items(niche=niche, search=q, include_ai=True)
    niches = sorted({it["niche"] for it in list_portfolio_items(include_ai=True) if it.get("niche")})
    past_links = list_past_work_links(search=q, only_enabled=False, include_ai=True)
    return {
        "items": items,
        "niches": niches,
        "rules": list_portfolio_rules(),
        "past_work_links": past_links,
    }


@app.post("/api/portfolio/items")
async def api_create_portfolio_item(body: PortfolioItemCreatePayload):
    if not body.title.strip() or not body.url.strip():
        raise HTTPException(status_code=400, detail="Title and URL are required.")
    try:
        item = create_portfolio_item(
            title=body.title,
            niche=body.niche,
            url=body.url,
            item_type=body.item_type,
            keywords=body.keywords,
            is_ai_video=body.is_ai_video,
            notes=body.notes,
        )
        cloud_sync_manager.trigger_push_async(include_portfolio=True)
        return {"item": item, "usage": get_usage_summary()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not save portfolio item: {exc}")


@app.patch("/api/portfolio/items/{item_id}")
async def api_update_portfolio_item(item_id: int, body: PortfolioItemPatchPayload):
    updated = update_portfolio_item(item_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Portfolio item not found")
    cloud_sync_manager.trigger_push_async(include_portfolio=True)
    return {"item": updated}


@app.delete("/api/portfolio/items/{item_id}")
async def api_delete_portfolio_item(item_id: int):
    if not delete_portfolio_item(item_id):
        raise HTTPException(status_code=404, detail="Portfolio item not found")
    cloud_sync_manager.trigger_push_async(include_portfolio=True)
    return {"deleted": True, "usage": get_usage_summary()}


@app.get("/api/portfolio/rules")
async def api_list_portfolio_rules():
    return {"rules": list_portfolio_rules()}


@app.post("/api/portfolio/rules")
async def api_create_portfolio_rule(body: PortfolioRuleCreatePayload):
    if not body.portfolio_item_ids:
        raise HTTPException(status_code=400, detail="Select at least one portfolio item.")
    rule = create_portfolio_rule(
        niche=body.niche,
        keywords=body.keywords,
        portfolio_item_ids=body.portfolio_item_ids,
        note=body.note,
    )
    return {"rule": rule, "usage": get_usage_summary()}


@app.patch("/api/portfolio/rules/{rule_id}")
async def api_toggle_portfolio_rule(rule_id: int, body: PortfolioRuleTogglePayload):
    if not toggle_portfolio_rule(rule_id, body.enabled):
        raise HTTPException(status_code=404, detail="Portfolio rule not found")
    return {"updated": True}


@app.delete("/api/portfolio/rules/{rule_id}")
async def api_delete_portfolio_rule(rule_id: int):
    if not delete_portfolio_rule(rule_id):
        raise HTTPException(status_code=404, detail="Portfolio rule not found")
    return {"deleted": True, "usage": get_usage_summary()}


@app.post("/api/jobs/{job_id}/fix-portfolio")
async def api_fix_job_portfolio(job_id: str, body: FixPortfolioPayload):
    job = get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    selected_ids = list(body.portfolio_item_ids)
    created_item = None
    if body.new_item and body.new_item.url.strip() and body.new_item.title.strip():
        created_item = create_portfolio_item(
            title=body.new_item.title,
            niche=body.new_item.niche or body.niche or "General",
            url=body.new_item.url,
            item_type=body.new_item.item_type,
            keywords=body.new_item.keywords or body.keywords,
            is_ai_video=body.new_item.is_ai_video,
            notes=body.new_item.notes,
        )
        if created_item.get("id"):
            selected_ids.append(int(created_item["id"]))

    if not selected_ids:
        raise HTTPException(status_code=400, detail="Please select or add at least one portfolio item.")

    chosen_items = [it for i in selected_ids if (it := get_portfolio_item(int(i)))]
    if not chosen_items:
        raise HTTPException(status_code=400, detail="Selected portfolio items were not found.")

    chosen_urls = [it["url"] for it in chosen_items]
    chosen_titles = ", ".join(it["title"] for it in chosen_items)
    rule_keywords = body.keywords.strip() or infer_job_keywords(job, max_kw=5)
    rule_niche = body.niche.strip() or chosen_items[0].get("niche", "")

    # 1. Save permanent routing rule in portfolio_rules so future matching jobs never repeat the mistake
    rule = create_portfolio_rule(
        niche=rule_niche,
        keywords=rule_keywords,
        portfolio_item_ids=[it["id"] for it in chosen_items],
        note=body.note.strip() or f"Learned from job: {job['title'][:60]}",
    )

    # 2. Either replace links instantly ($0) or regenerate via Gemini with corrected links
    if body.action_mode == "regenerate":
        custom_note = (
            f"IMPORTANT PORTFOLIO FIX: Replace the portfolio links in the cover letter with ONLY these exact verified links: "
            f"{', '.join(chosen_urls)} ({chosen_titles}). Update portfolio_note accordingly."
        )
        try:
            analysis, usage = await asyncio.to_thread(
                analyze_job_with_gemini, job, None, None, custom_note, "regenerate"
            )
            updated = update_job_content(
                job_id,
                cover_letter=analysis.cover_letter,
                portfolio_note=analysis.portfolio_note or f"Fixed portfolio -> {chosen_titles}",
                gemini_model=usage["model"],
                prompt_tokens=usage["prompt_tokens"],
                output_tokens=usage["output_tokens"],
                cached_tokens=usage["cached_tokens"],
                estimated_cost_usd=usage["cost_usd"],
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Rule saved, but regeneration failed: {exc}")
    else:
        new_letter = strip_em_dashes(replace_links_in_cover_letter(job.get("cover_letter", ""), chosen_urls))
        updated_note = f"Fixed & taught portfolio: {chosen_titles} (Rule saved for: {rule_keywords})"
        updated = update_job_content(
            job_id,
            cover_letter=new_letter,
            portfolio_note=updated_note,
        )

    usage_summary = get_usage_summary()
    broadcast_event("job_updated", {"job": updated, "usage": usage_summary})
    return {
        "job": updated,
        "rule": rule,
        "created_item": created_item,
        "usage": usage_summary,
    }


# ---------------- Training Center Endpoints ----------------

@app.post("/api/jobs/{job_id}/save-and-train")
async def api_save_and_train(job_id: str, body: SaveAndTrainPayload):
    job = get_job_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    cleaned_final = strip_em_dashes(body.cover_letter)
    original_draft = job.get("original_cover_letter") or job.get("cover_letter") or ""
    updated_job = update_job_content(job_id, cover_letter=cleaned_final)

    change_summary = body.change_summary.strip()
    suggested_rule = ""
    if not change_summary and body.summarize_with_ai:
        diff_info = await asyncio.to_thread(
            summarize_edit_with_gemini, original_draft, cleaned_final, job.get("title", "")
        )
        change_summary = diff_info.get("change_summary", "")
        suggested_rule = diff_info.get("suggested_rule", "")

    niche = body.niche.strip() or job.get("niche") or "General"
    keywords = body.job_keywords.strip() or infer_job_keywords(job)
    portfolio_used = ", ".join(extract_urls_from_text(cleaned_final))

    example = create_training_example(
        job_id=job_id,
        job_title=job.get("title", ""),
        niche=niche,
        job_keywords=keywords,
        original_ai_draft=original_draft,
        user_final_letter=cleaned_final,
        portfolio_used=portfolio_used,
        change_summary=change_summary,
    )
    usage_summary = get_usage_summary()
    broadcast_event("job_updated", {"job": updated_job, "usage": usage_summary})
    cloud_sync_manager.trigger_push_async(full_snapshot=True)
    return {
        "job": updated_job,
        "example": example,
        "change_summary": change_summary,
        "suggested_rule": suggested_rule,
        "usage": usage_summary,
    }


@app.get("/api/training/overview")
async def api_training_overview(q: str = Query("")):
    return {
        "style_rules": list_style_rules(),
        "chat_learned_rules": list_chat_learned_rules(search=q),
        "playbooks": list_niche_playbooks(),
        "examples": list_training_examples(search=q),
        "hired_jobs": list_hired_jobs(search=q),
        "voice_snippets": list_voice_snippets(limit=50),
        "sync_state": sync_service.get_sync_state(),
        "usage": get_usage_summary(),
    }


# ---------------- Phase 2: Proposals Tracker, Hired Jobs, Past Links & Daily Sync ----------------

@app.get("/api/mcp/tools")
async def api_mcp_tools():
    return {
        "status": mcp_manager.get_status(),
        "cache": load_cached_mcp_tool_map(),
    }


@app.get("/api/proposals")
async def api_list_proposals(
    status: str = Query("all", pattern="^(all|sent|viewed|message_received|hired|declined)$"),
    q: str = Query(""),
):
    return {
        "proposals": list_proposals(status_filter=status, search=q),
        "sync_state": sync_service.get_sync_state(),
        "usage": get_usage_summary(),
    }


@app.post("/api/proposals/refresh")
async def api_refresh_proposals():
    res = await sync_service.sync_proposals_status(silent_if_disconnected=False)
    return {
        "summary": res,
        "proposals": list_proposals(),
        "sync_state": sync_service.get_sync_state(),
        "usage": get_usage_summary(),
    }


@app.patch("/api/proposals/{proposal_id}")
async def api_patch_proposal(proposal_id: str, body: ProposalPatchPayload):
    existing = get_proposal(proposal_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Proposal not found")
    payload = dict(existing)
    if body.status is not None:
        if body.status not in ("sent", "viewed", "message_received", "hired", "declined"):
            raise HTTPException(status_code=400, detail="Invalid proposal status")
        payload["status"] = body.status
    if body.client_viewed is not None:
        payload["client_viewed"] = body.client_viewed
    if body.cover_letter_sent is not None:
        payload["cover_letter_sent"] = strip_em_dashes(body.cover_letter_sent)
    if body.portfolio_used is not None:
        payload["portfolio_used"] = body.portfolio_used

    saved, prev_status, changed = upsert_proposal(payload)
    if changed and prev_status is not None:
        sync_service._notify_proposal_transition(saved, prev_status, saved["status"])
    if saved.get("status") == "hired":
        sync_service.capture_hired_from_proposal(saved)
    return {"proposal": saved, "usage": get_usage_summary()}


@app.delete("/api/proposals/{proposal_id}")
async def api_delete_proposal(proposal_id: str):
    if not delete_proposal(proposal_id):
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {"deleted": True, "usage": get_usage_summary()}


@app.get("/api/hired-jobs")
async def api_list_hired_jobs(q: str = Query("")):
    return {"hired_jobs": list_hired_jobs(search=q), "usage": get_usage_summary()}


@app.post("/api/hired-jobs")
async def api_upsert_hired_job(body: HiredJobCreatePayload):
    if not body.job_title.strip():
        raise HTTPException(status_code=400, detail="Job title is required.")
    rec = upsert_hired_job(
        {
            "contract_id": body.contract_id or "",
            "job_id": body.job_id,
            "job_title": body.job_title,
            "niche": body.niche,
            "keywords": body.keywords,
            "client_name": body.client_name,
            "client_country": body.client_country,
            "budget_or_rate": body.budget_or_rate,
            "cover_letter_sent": strip_em_dashes(body.cover_letter_sent),
            "portfolio_links_used": body.portfolio_links_used,
            "hired_at": body.hired_at,
            "source": "manual",
        }
    )
    return {"hired_job": rec, "usage": get_usage_summary()}


@app.delete("/api/hired-jobs/{contract_id}")
async def api_delete_hired_job(contract_id: str):
    if not delete_hired_job(contract_id):
        raise HTTPException(status_code=404, detail="Hired job record not found")
    return {"deleted": True, "usage": get_usage_summary()}


@app.get("/api/past-work-links")
async def api_list_past_work_links(q: str = Query("")):
    return {"past_work_links": list_past_work_links(search=q, only_enabled=False, include_ai=True)}


@app.patch("/api/past-work-links/{link_id}")
async def api_patch_past_work_link(link_id: int, body: PastWorkLinkPatchPayload):
    updated = update_past_work_link(link_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Past work link not found")
    return {"link": updated, "usage": get_usage_summary()}


@app.delete("/api/past-work-links/{link_id}")
async def api_delete_past_work_link(link_id: int):
    if not delete_past_work_link(link_id):
        raise HTTPException(status_code=404, detail="Past work link not found")
    return {"deleted": True, "usage": get_usage_summary()}


@app.delete("/api/voice-snippets/{snippet_id}")
async def api_delete_voice_snippet(snippet_id: int):
    if not delete_voice_snippet(snippet_id):
        raise HTTPException(status_code=404, detail="Voice snippet not found")
    return {"deleted": True, "usage": get_usage_summary()}


@app.post("/api/sync/daily")
async def api_run_daily_sync():
    asyncio.create_task(sync_service.run_daily_sync(silent_if_disconnected=False))
    return {"started": True, "sync_state": sync_service.get_sync_state()}


@app.get("/api/sync/state")
async def api_get_sync_state():
    return sync_service.get_sync_state()


# ---------------- v1.3.0: Shared Cloud Hub & Mobile Companion Pairing ----------------

class CloudTogglePayload(BaseModel):
    enabled: bool


@app.get("/api/cloud/status")
async def api_cloud_status():
    return cloud_sync_manager.get_status()


@app.post("/api/cloud/register")
async def api_cloud_register():
    return await cloud_sync_manager.ensure_registered(force_register=False)


@app.post("/api/cloud/regenerate-code")
async def api_cloud_regenerate_code():
    try:
        return await cloud_sync_manager.regenerate_pairing_code()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/cloud/sync-now")
async def api_cloud_sync_now():
    return await cloud_sync_manager.sync_now(full_snapshot=True)


@app.post("/api/cloud/toggle")
async def api_cloud_toggle(body: CloudTogglePayload):
    st = cloud_sync_manager.set_enabled(body.enabled)
    if body.enabled:
        asyncio.create_task(cloud_sync_manager.sync_now(full_snapshot=True))
    return st


# ---------------- v1.7.0: 1-Click Antigravity (and Multi-Agent) MCP Connector ----------------

class AntigravityAgentPayload(BaseModel):
    agent_id: str = "antigravity"


@app.get("/api/antigravity-mcp/status")
async def api_antigravity_mcp_status():
    return get_antigravity_mcp_status()


@app.post("/api/antigravity-mcp/install")
async def api_antigravity_mcp_install(body: AntigravityAgentPayload):
    try:
        res = install_antigravity_mcp(agent_id=body.agent_id)
        return {**res, "status": get_antigravity_mcp_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/antigravity-mcp/uninstall")
async def api_antigravity_mcp_uninstall(body: AntigravityAgentPayload):
    try:
        res = uninstall_antigravity_mcp(agent_id=body.agent_id)
        return {**res, "status": get_antigravity_mcp_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/antigravity-mcp/test")
async def api_antigravity_mcp_test():
    return await asyncio.to_thread(test_antigravity_mcp_handshake)


@app.post("/api/training/style-rules")
async def api_create_style_rule(body: StyleRuleCreatePayload):
    if not body.title.strip() or not body.rule_text.strip():
        raise HTTPException(status_code=400, detail="Title and rule text are required.")
    rule = create_style_rule(body.title, body.category, body.rule_text, source=body.source)
    return {"rule": rule, "usage": get_usage_summary()}


@app.patch("/api/training/style-rules/{rule_id}")
async def api_patch_style_rule(rule_id: int, body: StyleRulePatchPayload):
    updated = update_style_rule(rule_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Style rule not found")
    return {"rule": updated, "usage": get_usage_summary()}


@app.delete("/api/training/style-rules/{rule_id}")
async def api_delete_style_rule(rule_id: int):
    if not delete_style_rule(rule_id):
        raise HTTPException(status_code=404, detail="Style rule not found")
    return {"deleted": True, "usage": get_usage_summary()}


@app.post("/api/training/playbooks")
async def api_upsert_playbook(body: PlaybookUpsertPayload):
    if not body.niche.strip() or not body.instructions.strip():
        raise HTTPException(status_code=400, detail="Niche and instructions are required.")
    pb = upsert_niche_playbook(
        niche=body.niche,
        title=body.title or body.niche,
        keywords=body.keywords,
        instructions=body.instructions,
        enabled=body.enabled,
        playbook_id=body.id,
    )
    return {"playbook": pb}


@app.delete("/api/training/playbooks/{playbook_id}")
async def api_delete_playbook(playbook_id: int):
    if not delete_niche_playbook(playbook_id):
        raise HTTPException(status_code=404, detail="Playbook not found")
    return {"deleted": True}


@app.patch("/api/training/examples/{example_id}")
async def api_patch_training_example(example_id: int, body: TrainingExamplePatchPayload):
    updated = update_training_example(example_id, body.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Training example not found")
    return {"example": updated}


@app.delete("/api/training/examples/{example_id}")
async def api_delete_training_example(example_id: int):
    if not delete_training_example(example_id):
        raise HTTPException(status_code=404, detail="Training example not found")
    return {"deleted": True, "usage": get_usage_summary()}


# ---------------- Static Frontend & Assets ----------------

frontend_dir = get_frontend_dir()
assets_dir = get_assets_dir()

if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")


@app.get("/", response_class=HTMLResponse)
async def serve_index():
    index_path = get_frontend_dir() / "index.html"
    if not index_path.exists():
        return HTMLResponse("<h1>Nova Upwork Hunter frontend missing</h1>", status_code=500)
    return FileResponse(str(index_path))
