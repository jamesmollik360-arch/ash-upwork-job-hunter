"""
Multi-User Cloud Sync Client for Ash Upwork Job Hunter (v1.3.0).

Connects this Windows desktop instance to the shared Cloudflare Workers + D1
central sync hub (`https://jobs.diginovatech.com`) with strict per-user isolation:
  - Auto-registers on first launch (`POST /api/pair/register`) to receive a unique
    `user_id`, secret `pc_token`, and short 8-char `pairing_code` (`ASH-XXXX-XX`).
  - Pushes latest jobs, proposals, and portfolio items after scans, backfills,
    proposal refreshes, and cover letter edits (`POST /api/sync/push`).
  - Polls every 60 seconds to pick up & execute queued mobile `remote_actions`
    (`mark_applied`, `save`, `dismiss`, `request_scan`, `save_cover_letter`) and
    acknowledges them via `POST /api/sync/ack`.
"""
from __future__ import annotations

import asyncio
import json
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from backend.config_manager import load_config, save_config
from backend.database import (
    get_job_by_id,
    get_usage_summary,
    list_jobs,
    list_portfolio_items,
    list_proposals,
    list_rejected_jobs,
    update_job_content,
    update_job_status,
    upsert_proposal,
)
from backend.filters import strip_em_dashes
from backend.training_engine import extract_urls_from_text
from version import APP_VERSION, CLOUD_SYNC_URL


def _http_json(
    method: str,
    path: str,
    payload: Optional[dict[str, Any]] = None,
    token: str = "",
    timeout: float = 15.0,
) -> dict[str, Any]:
    url = f"{CLOUD_SYNC_URL.rstrip('/')}{path}"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"AshUpworkJobHunter-Desktop/{APP_VERSION}",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    data_bytes = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8") if method == "POST" else None
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        detail = body
        try:
            parsed = json.loads(body)
            detail = parsed.get("error") or parsed.get("detail") or body
        except Exception:
            pass
        raise RuntimeError(f"Cloud Hub HTTP {exc.code}: {detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"Cloud Hub unreachable: {exc}") from exc


class CloudSyncManager:
    def __init__(
        self,
        broadcast_event: Callable[[str, dict[str, Any]], None],
        request_scan_callback: Optional[Callable[[], Any]] = None,
        rescue_job_callback: Optional[Callable[[str], Any]] = None,
        status_provider: Optional[Callable[[], dict[str, Any]]] = None,
        scanner_control_callback: Optional[Callable[[str, dict[str, Any]], Any]] = None,
    ):
        self.broadcast = broadcast_event
        self._request_scan_cb = request_scan_callback
        self._rescue_job_cb = rescue_job_callback
        self._status_provider = status_provider
        self._scanner_control_cb = scanner_control_callback
        self._sync_lock = asyncio.Lock()
        self._is_syncing = False
        self._last_sync_epoch: float = 0.0
        self._last_sync_iso: str = ""
        self._last_error: str = ""
        self._last_counts: dict[str, int] = {}

    def set_request_scan_callback(self, fn: Callable[[], Any]) -> None:
        self._request_scan_cb = fn

    def set_rescue_job_callback(self, fn: Callable[[str], Any]) -> None:
        self._rescue_job_cb = fn

    def set_status_provider(self, fn: Callable[[], dict[str, Any]]) -> None:
        self._status_provider = fn

    def set_scanner_control_callback(self, fn: Callable[[str, dict[str, Any]], Any]) -> None:
        self._scanner_control_cb = fn

    def _get_pc_status(self) -> dict[str, Any]:
        if self._status_provider is not None:
            try:
                st = self._status_provider() or {}
                return {
                    "scanner_paused": bool(st.get("scanner_paused")),
                    "scan_in_progress": bool(st.get("scan_in_progress")),
                    "next_scan_at": str(st.get("next_scan_at") or ""),
                    "today_api_cost": float(st.get("today_api_cost") or 0.0),
                }
            except Exception:
                pass
        cfg = load_config()
        usage = get_usage_summary()
        return {
            "scanner_paused": bool(cfg.scheduler_paused),
            "scan_in_progress": False,
            "next_scan_at": "",
            "today_api_cost": float(usage.get("today_cost_usd") or 0.0),
        }

    def get_status(self) -> dict[str, Any]:
        cfg = load_config()
        seconds_ago = int(time.time() - self._last_sync_epoch) if self._last_sync_epoch > 0 else None
        return {
            "cloud_url": CLOUD_SYNC_URL,
            "enabled": bool(cfg.cloud_sync_enabled),
            "registered": bool(cfg.cloud_pc_token and cfg.cloud_user_id),
            "user_id": cfg.cloud_user_id,
            "pairing_code": cfg.cloud_pairing_code,
            "pairing_expires_at": cfg.cloud_pairing_expires_at,
            "is_syncing": self._is_syncing,
            "last_sync_iso": self._last_sync_iso,
            "last_sync_seconds_ago": seconds_ago,
            "last_error": self._last_error,
            "last_counts": dict(self._last_counts),
        }

    def _emit_status(self) -> None:
        self.broadcast("cloud_sync_state", self.get_status())

    def set_enabled(self, enabled: bool) -> dict[str, Any]:
        cfg = load_config()
        cfg.cloud_sync_enabled = bool(enabled)
        save_config(cfg)
        st = self.get_status()
        self._emit_status()
        return st

    async def ensure_registered(self, force_register: bool = False) -> dict[str, Any]:
        cfg = load_config()
        if not cfg.cloud_sync_enabled and not force_register:
            return self.get_status()
        if cfg.cloud_pc_token and cfg.cloud_user_id and not force_register:
            return self.get_status()

        display_name = cfg.mcp.org_name or socket.gethostname() or "Windows PC"
        try:
            res = await asyncio.to_thread(
                _http_json,
                "POST",
                "/api/pair/register",
                {"display_name": display_name},
            )
            cfg = load_config()
            cfg.cloud_user_id = str(res.get("user_id") or "")
            cfg.cloud_pc_token = str(res.get("pc_token") or "")
            cfg.cloud_pairing_code = str(res.get("pairing_code") or "")
            cfg.cloud_pairing_expires_at = str(res.get("pairing_expires_at") or "")
            save_config(cfg)
            self._last_error = ""
        except Exception as exc:
            self._last_error = str(exc)
        st = self.get_status()
        self._emit_status()
        return st

    async def regenerate_pairing_code(self) -> dict[str, Any]:
        cfg = load_config()
        if not cfg.cloud_pc_token or not cfg.cloud_user_id:
            return await self.ensure_registered(force_register=True)

        try:
            res = await asyncio.to_thread(
                _http_json,
                "POST",
                "/api/pair/regenerate",
                {},
                cfg.cloud_pc_token,
            )
            cfg = load_config()
            cfg.cloud_pairing_code = str(res.get("pairing_code") or "")
            cfg.cloud_pairing_expires_at = str(res.get("pairing_expires_at") or "")
            save_config(cfg)
            self._last_error = ""
        except Exception as exc:
            # If token was invalidated/reset on cloud DB, cleanly re-register
            if "401" in str(exc):
                return await self.ensure_registered(force_register=True)
            self._last_error = str(exc)
            raise
        finally:
            self._emit_status()
        return self.get_status()

    def _build_sync_payload(self, include_data: bool = True) -> dict[str, Any]:
        cfg = load_config()
        display_name = cfg.mcp.org_name or socket.gethostname() or "Windows PC"
        if not include_data:
            return {"display_name": display_name, "jobs": [], "proposals": [], "portfolio_items": []}

        raw_jobs = list_jobs(status_filter="all", limit=150)
        jobs_payload = [
            {
                "job_id": j["job_id"],
                "title": j.get("title") or "",
                "budget": j.get("budget_text") or "",
                "niche": j.get("niche") or "",
                "country": j.get("country") or "Unknown",
                "connects": j.get("connects_required"),
                "warnings": j.get("all_warnings") or [],
                "bangla_summary": j.get("bangla_summary_bullets") or [],
                "portfolio_note": j.get("portfolio_note") or "",
                "cover_letter": j.get("cover_letter") or "",
                "screening_answers": j.get("screening_answers") or [],
                "attachments": j.get("attachments") or [],
                "apply_url": j.get("apply_url") or "",
                "details_url": j.get("details_url") or "",
                "status": j.get("status") or "new",
                "posted_at": j.get("posted_time_bd") or "",
                "updated_at": j.get("updated_at") or datetime.now(timezone.utc).isoformat(),
            }
            for j in raw_jobs
        ]

        raw_props = list_proposals(status_filter="all", limit=100)
        props_payload = [
            {
                "proposal_id": p["proposal_id"],
                "job_id": p.get("job_id") or "",
                "job_title": p.get("job_title") or "",
                "status": p.get("status") or "sent",
                "client_viewed": p.get("client_viewed"),
                "last_message_at": p.get("last_message_at") or "",
                "cover_letter_sent": p.get("cover_letter_sent") or "",
                "updated_at": p.get("updated_at") or datetime.now(timezone.utc).isoformat(),
            }
            for p in raw_props
        ]

        raw_port = list_portfolio_items(include_ai=True)
        port_payload = [
            {
                "id": int(it["id"]),
                "title": it.get("title") or "",
                "niche": it.get("niche") or "General",
                "url": it.get("url") or "",
                "item_type": it.get("item_type") or "folder",
                "keywords": it.get("keywords") or "",
                "is_ai_video": bool(it.get("is_ai_video")),
            }
            for it in raw_port
        ]

        raw_rejected = list_rejected_jobs(stage="all", limit=200)
        stage_labels = {
            "local_stage1": "Stage 1",
            "local_stage2": "Stage 2",
            "gemini_stage3": "Stage 3",
        }
        rejected_payload = [
            {
                "job_id": r["job_id"],
                "title": r.get("title") or "Untitled Job",
                "budget": r.get("budget_text") or "",
                "country": r.get("country") or "Unknown",
                "connects": r.get("connects_required"),
                "reject_stage": stage_labels.get(str(r.get("stage") or ""), str(r.get("stage") or "Stage 1")),
                "reject_reason": r.get("reject_reason") or "Rejected",
                "details_url": r.get("details_url") or "",
                "rejected_at": r.get("rejected_at") or datetime.now(timezone.utc).isoformat(),
            }
            for r in raw_rejected
        ]

        return {
            "display_name": display_name,
            "pc_status": self._get_pc_status(),
            "jobs": jobs_payload,
            "proposals": props_payload,
            "portfolio_items": port_payload,
            "rejected_jobs": rejected_payload,
            "replace_portfolio": True,
            "replace_rejected": True,
        }

    async def _apply_remote_actions(self, actions: list[dict[str, Any]]) -> tuple[list[int], bool, bool]:
        acked_ids: list[int] = []
        trigger_scan = False
        changed_any = False
        needs_full_push = False
        needs_heartbeat = False

        for act in actions:
            aid = int(act.get("id") or 0)
            atype = str(act.get("action_type") or "").strip()
            jid = str(act.get("job_id") or "").strip()
            payload = act.get("payload") if isinstance(act.get("payload"), dict) else {}

            try:
                if atype in ("pause_scanner", "resume_scanner", "scan_now", "request_scan"):
                    norm_type = "scan_now" if atype == "request_scan" else atype
                    if self._scanner_control_cb is not None:
                        res = self._scanner_control_cb(norm_type, payload)
                        if asyncio.iscoroutine(res):
                            await res
                        needs_heartbeat = True
                    elif norm_type == "scan_now":
                        trigger_scan = True
                        needs_heartbeat = True
                elif jid and atype == "rescue_job" and self._rescue_job_cb is not None:
                    res = self._rescue_job_cb(jid)
                    if asyncio.iscoroutine(res):
                        await res
                    changed_any = True
                    needs_full_push = True
                elif jid and atype in ("mark_applied", "save", "dismiss"):
                    status_map = {"mark_applied": "applied", "save": "saved", "dismiss": "dismissed"}
                    updated = update_job_status(jid, status_map[atype])
                    if updated and atype == "mark_applied":
                        cl = (updated.get("cover_letter") or "").strip()
                        upsert_proposal(
                            {
                                "proposal_id": f"local_{updated['job_id']}",
                                "job_id": updated["job_id"],
                                "job_title": updated.get("title") or "Applied Job",
                                "status": "sent",
                                "cover_letter_sent": cl,
                                "portfolio_used": "\n".join(extract_urls_from_text(cl)),
                                "client_name": updated.get("client_name") or "",
                                "budget_or_rate": updated.get("budget_text") or "",
                                "source": "local",
                            }
                        )
                    if updated:
                        changed_any = True
                        self.broadcast("job_updated", {"job": updated, "usage": get_usage_summary()})
                elif jid and atype == "save_cover_letter":
                    new_cl = strip_em_dashes(str(payload.get("cover_letter") or ""))
                    if new_cl and get_job_by_id(jid):
                        updated = update_job_content(jid, cover_letter=new_cl)
                        if updated:
                            changed_any = True
                            self.broadcast("job_updated", {"job": updated, "usage": get_usage_summary()})
                if aid > 0:
                    acked_ids.append(aid)
            except Exception as exc:
                self._last_error = f"Remote action '{atype}' failed: {exc}"
                if aid > 0:
                    acked_ids.append(aid)

        if trigger_scan and self._request_scan_cb is not None:
            try:
                self._request_scan_cb()
            except Exception:
                pass

        if changed_any:
            self.broadcast("cloud_actions_applied", {"count": len(acked_ids), "usage": get_usage_summary()})
        return acked_ids, needs_full_push, needs_heartbeat

    async def heartbeat(self) -> dict[str, Any]:
        """
        Lightweight 30-second PC status heartbeat & remote-action poll (`/api/sync/heartbeat`).
        Keeps running even when the job scanner is PAUSED so remote Start/Pause/Scan commands
        execute within seconds and mobile always sees accurate online/paused/countdown status.
        """
        cfg = load_config()
        if not cfg.cloud_sync_enabled:
            return self.get_status()
        if self._sync_lock.locked():
            return self.get_status()

        async with self._sync_lock:
            try:
                if not cfg.cloud_pc_token or not cfg.cloud_user_id:
                    await self.ensure_registered()
                    cfg = load_config()
                if not cfg.cloud_pc_token:
                    return self.get_status()

                display_name = cfg.mcp.org_name or socket.gethostname() or "Windows PC"
                st_payload = self._get_pc_status()
                st_payload["display_name"] = display_name

                res = await asyncio.to_thread(
                    _http_json,
                    "POST",
                    "/api/sync/heartbeat",
                    st_payload,
                    cfg.cloud_pc_token,
                )

                actions = res.get("remote_actions") or []
                acked: list[int] = []
                needs_full_push = False
                needs_heartbeat = False
                if actions:
                    acked, needs_full_push, needs_heartbeat = await self._apply_remote_actions(actions)
                    if acked:
                        await asyncio.to_thread(
                            _http_json,
                            "POST",
                            "/api/sync/ack",
                            {"action_ids": acked},
                            cfg.cloud_pc_token,
                        )
                    if needs_full_push:
                        follow_payload = await asyncio.to_thread(self._build_sync_payload, True)
                        res = await asyncio.to_thread(
                            _http_json,
                            "POST",
                            "/api/sync/push",
                            follow_payload,
                            cfg.cloud_pc_token,
                        )
                    elif needs_heartbeat:
                        # Push fresh scanner_paused / scan_in_progress / next_scan_at right after command
                        st_after = self._get_pc_status()
                        st_after["display_name"] = display_name
                        res = await asyncio.to_thread(
                            _http_json,
                            "POST",
                            "/api/sync/heartbeat",
                            st_after,
                            cfg.cloud_pc_token,
                        )

                self._last_sync_epoch = time.time()
                self._last_sync_iso = str(res.get("synced_at") or datetime.now(timezone.utc).isoformat())
                self._last_error = ""
            except Exception as exc:
                self._last_error = str(exc)
            finally:
                self._emit_status()
            return self.get_status()

    async def sync_now(self, full_snapshot: bool = True) -> dict[str, Any]:
        cfg = load_config()
        if not cfg.cloud_sync_enabled:
            return self.get_status()
        if self._sync_lock.locked():
            return self.get_status()

        async with self._sync_lock:
            self._is_syncing = True
            self._emit_status()
            try:
                if not cfg.cloud_pc_token or not cfg.cloud_user_id:
                    await self.ensure_registered()
                    cfg = load_config()
                if not cfg.cloud_pc_token:
                    return self.get_status()

                payload = await asyncio.to_thread(self._build_sync_payload, full_snapshot)
                res = await asyncio.to_thread(
                    _http_json,
                    "POST",
                    "/api/sync/push",
                    payload,
                    cfg.cloud_pc_token,
                )

                actions = res.get("remote_actions") or []
                acked: list[int] = []
                needs_full_push = False
                needs_heartbeat = False
                if actions:
                    acked, needs_full_push, needs_heartbeat = await self._apply_remote_actions(actions)
                    if acked:
                        await asyncio.to_thread(
                            _http_json,
                            "POST",
                            "/api/sync/ack",
                            {"action_ids": acked},
                            cfg.cloud_pc_token,
                        )
                    if needs_full_push:
                        follow_payload = await asyncio.to_thread(self._build_sync_payload, True)
                        res = await asyncio.to_thread(
                            _http_json,
                            "POST",
                            "/api/sync/push",
                            follow_payload,
                            cfg.cloud_pc_token,
                        )
                    elif needs_heartbeat:
                        st_after = self._get_pc_status()
                        st_after["display_name"] = cfg.mcp.org_name or socket.gethostname() or "Windows PC"
                        res = await asyncio.to_thread(
                            _http_json,
                            "POST",
                            "/api/sync/heartbeat",
                            st_after,
                            cfg.cloud_pc_token,
                        )

                self._last_sync_epoch = time.time()
                self._last_sync_iso = str(res.get("synced_at") or datetime.now(timezone.utc).isoformat())
                self._last_error = ""
                self._last_counts = {
                    "jobs": int(res.get("jobs_upserted", 0)),
                    "proposals": int(res.get("proposals_upserted", 0)),
                    "portfolio": int(res.get("portfolio_upserted", 0)),
                    "rejected": int(res.get("rejected_upserted", 0)),
                    "remote_actions": len(acked),
                }
            except Exception as exc:
                self._last_error = str(exc)
            finally:
                self._is_syncing = False
                self._emit_status()
            return self.get_status()

    def trigger_push_async(self, full_snapshot: bool = True) -> None:
        """Fire-and-forget background push to Cloud Hub after local changes."""
        if not load_config().cloud_sync_enabled:
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.sync_now(full_snapshot=full_snapshot))
        except RuntimeError:
            pass

    def trigger_heartbeat_async(self) -> None:
        """Fire-and-forget lightweight heartbeat after local Pause/Play or scan start."""
        if not load_config().cloud_sync_enabled:
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.heartbeat())
        except RuntimeError:
            pass
