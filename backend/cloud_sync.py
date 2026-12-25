"""
Delta-Sync Multi-User Cloud Sync Client for Ash Upwork Job Hunter (v1.8.0).

Optimized for minimal Cloudflare D1 `rows_written` (< 500 writes/day per active user):
  - Persists content fingerprints per synced row in `%APPDATA%\\AshUpworkJobHunter\\sync_state.json`.
  - Computes exact PC-side diffs across `jobs`, `proposals`, `portfolio_items`, and `rejected_jobs`:
      * Sends ONLY new or changed rows plus explicit `deleted_*_ids` when deleted/rescued.
      * Portfolio items are only sent when actually added, edited, or deleted.
      * Skips `POST /api/sync/push` completely (0 HTTP push, 0 D1 writes) when nothing changed.
  - Zero-write 30-second remote action polling via `GET /api/sync/poll` (0 D1 writes).
  - Throttled single-row `POST /api/sync/heartbeat` (1 D1 write to `pc_status` only):
      * Sent immediately when `scanner_paused`, `scan_in_progress`, `next_scan_at`, or `today_api_cost` changes,
        OR once every 5 minutes (<= 288 writes/day max).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from backend.config_manager import load_config, save_config
from backend.database import (
    get_job_by_id,
    get_portfolio_item,
    get_proposal,
    get_rejected_job_by_id,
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
from backend.paths import get_sync_state_path
from backend.training_engine import extract_urls_from_text
from version import APP_VERSION, CLOUD_SYNC_URL

HEARTBEAT_INTERVAL_SEC = 300.0  # 5 minutes (max ~288 heartbeat writes/day)

_STAGE_LABELS = {
    "local_stage1": "Stage 1",
    "local_stage2": "Stage 2",
    "gemini_stage3": "Stage 3",
}


def _cloud_base_url() -> str:
    override = os.environ.get("ASH_CLOUD_SYNC_URL", "").strip()
    return (override or CLOUD_SYNC_URL).rstrip("/")


def _normalize_iso_utc(raw: Any) -> str:
    """Normalize any ISO-8601 timestamp to canonical UTC Z-suffix string for exact chronological sorting."""
    s = str(raw or "").strip()
    if not s:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fingerprint(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


def _http_json(
    method: str,
    path: str,
    payload: Optional[dict[str, Any]] = None,
    token: str = "",
    timeout: float = 15.0,
) -> dict[str, Any]:
    url = f"{_cloud_base_url()}{path}"
    headers = {
        "Accept": "application/json",
        "User-Agent": f"AshUpworkJobHunter-Desktop/{APP_VERSION}",
    }
    if method.upper() == "POST":
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    data_bytes = (
        json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
        if method.upper() == "POST"
        else None
    )
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method.upper())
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


def _empty_sync_state(user_id: str = "") -> dict[str, Any]:
    return {
        "user_id": user_id,
        "jobs": {},
        "proposals": {},
        "portfolio_items": {},
        "rejected_jobs": {},
        "last_heartbeat_fp": "",
        "last_heartbeat_epoch": 0.0,
    }


def _load_sync_state(user_id: str, state_path: Optional[Path] = None) -> dict[str, Any]:
    path = state_path or get_sync_state_path()
    if not path.is_file():
        return _empty_sync_state(user_id)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("user_id") != user_id:
            return _empty_sync_state(user_id)
        for key in ("jobs", "proposals", "portfolio_items", "rejected_jobs"):
            if not isinstance(data.get(key), dict):
                data[key] = {}
        data.setdefault("last_heartbeat_fp", "")
        data.setdefault("last_heartbeat_epoch", 0.0)
        return data
    except Exception:
        return _empty_sync_state(user_id)


def _save_sync_state(state: dict[str, Any], state_path: Optional[Path] = None) -> None:
    path = state_path or get_sync_state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


class CloudSyncManager:
    def __init__(
        self,
        broadcast_event: Callable[[str, dict[str, Any]], None],
        request_scan_callback: Optional[Callable[[], Any]] = None,
        rescue_job_callback: Optional[Callable[[str], Any]] = None,
        status_provider: Optional[Callable[[], dict[str, Any]]] = None,
        scanner_control_callback: Optional[Callable[[str, dict[str, Any]], Any]] = None,
        sync_state_path: Optional[Path] = None,
    ):
        self.broadcast = broadcast_event
        self._request_scan_cb = request_scan_callback
        self._rescue_job_cb = rescue_job_callback
        self._status_provider = status_provider
        self._scanner_control_cb = scanner_control_callback
        self._sync_state_path = sync_state_path
        self._sync_lock = asyncio.Lock()
        self._is_syncing = False
        self._last_sync_epoch: float = 0.0
        self._last_sync_iso: str = ""
        self._last_error: str = ""
        self._last_counts: dict[str, int] = {}
        self._last_rows_written: int = 0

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
                    "today_api_cost": round(float(st.get("today_api_cost") or 0.0), 4),
                }
            except Exception:
                pass
        cfg = load_config()
        usage = get_usage_summary()
        return {
            "scanner_paused": bool(cfg.scheduler_paused),
            "scan_in_progress": False,
            "next_scan_at": "",
            "today_api_cost": round(float(usage.get("today_cost_usd") or 0.0), 4),
        }

    def get_status(self) -> dict[str, Any]:
        cfg = load_config()
        seconds_ago = int(time.time() - self._last_sync_epoch) if self._last_sync_epoch > 0 else None
        return {
            "cloud_url": _cloud_base_url(),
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
            "last_rows_written": self._last_rows_written,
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
            if "401" in str(exc):
                return await self.ensure_registered(force_register=True)
            self._last_error = str(exc)
            raise
        finally:
            self._emit_status()
        return self.get_status()

    def _compute_delta_payload(
        self,
        user_id: str,
        include_portfolio: bool = True,
    ) -> tuple[Optional[dict[str, Any]], dict[str, Any], dict[str, int]]:
        """
        Compute exact row-level delta against persisted `sync_state.json`.
        Returns `(payload_or_None, next_state, change_summary)`:
          - If 0 rows changed and 0 deletions exist across all tables, returns `payload=None`
            so caller skips `POST /api/sync/push` completely (0 HTTP push, 0 D1 writes).
        """
        cfg = load_config()
        display_name = cfg.mcp.org_name or socket.gethostname() or "Windows PC"
        prev_state = _load_sync_state(user_id, self._sync_state_path)
        next_state = {
            "user_id": user_id,
            "jobs": dict(prev_state["jobs"]),
            "proposals": dict(prev_state["proposals"]),
            "portfolio_items": dict(prev_state["portfolio_items"]),
            "rejected_jobs": dict(prev_state["rejected_jobs"]),
            "last_heartbeat_fp": prev_state.get("last_heartbeat_fp", ""),
            "last_heartbeat_epoch": float(prev_state.get("last_heartbeat_epoch", 0.0) or 0.0),
        }

        # 1. Delta Jobs
        raw_jobs = list_jobs(status_filter="all", limit=150)
        changed_jobs: list[dict[str, Any]] = []
        seen_job_ids: set[str] = set()
        for j in raw_jobs:
            jid = str(j["job_id"])
            seen_job_ids.add(jid)
            content_fields = {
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
                "posted_at": _normalize_iso_utc(j.get("posted_at_utc") or j.get("created_at")),
                "proposals_count": str(j.get("proposals") or "").strip(),
                "description": str(j.get("description") or ""),
                "category": str(j.get("category") or "").strip(),
            }
            fp = _fingerprint(content_fields)
            if prev_state["jobs"].get(jid) != fp:
                row_out = {
                    "job_id": jid,
                    **content_fields,
                    "updated_at": j.get("updated_at") or datetime.now(timezone.utc).isoformat(),
                }
                if j.get("rescued"):
                    row_out["rescued"] = True
                changed_jobs.append(row_out)
                next_state["jobs"][jid] = fp

        deleted_job_ids: list[str] = []
        for prev_jid in list(prev_state["jobs"].keys()):
            if prev_jid not in seen_job_ids and get_job_by_id(prev_jid) is None:
                deleted_job_ids.append(prev_jid)
                next_state["jobs"].pop(prev_jid, None)

        # 2. Delta Proposals
        raw_props = list_proposals(status_filter="all", limit=100)
        changed_props: list[dict[str, Any]] = []
        seen_prop_ids: set[str] = set()
        for p in raw_props:
            pid = str(p["proposal_id"])
            seen_prop_ids.add(pid)
            content_fields = {
                "job_id": p.get("job_id") or "",
                "job_title": p.get("job_title") or "",
                "status": p.get("status") or "sent",
                "client_viewed": p.get("client_viewed"),
                "last_message_at": p.get("last_message_at") or "",
                "cover_letter_sent": p.get("cover_letter_sent") or "",
            }
            fp = _fingerprint(content_fields)
            if prev_state["proposals"].get(pid) != fp:
                changed_props.append(
                    {
                        "proposal_id": pid,
                        **content_fields,
                        "updated_at": p.get("updated_at") or datetime.now(timezone.utc).isoformat(),
                    }
                )
                next_state["proposals"][pid] = fp

        deleted_proposal_ids: list[str] = []
        for prev_pid in list(prev_state["proposals"].keys()):
            if prev_pid not in seen_prop_ids and get_proposal(prev_pid) is None:
                deleted_proposal_ids.append(prev_pid)
                next_state["proposals"].pop(prev_pid, None)

        # 3. Delta Portfolio Items (only sent when actually added/edited/deleted)
        changed_portfolio: list[dict[str, Any]] = []
        deleted_portfolio_ids: list[int] = []
        if include_portfolio or not prev_state["portfolio_items"]:
            raw_port = list_portfolio_items(include_ai=True)
            seen_port_ids: set[str] = set()
            for it in raw_port:
                iid = int(it["id"])
                iid_str = str(iid)
                seen_port_ids.add(iid_str)
                content_fields = {
                    "title": it.get("title") or "",
                    "niche": it.get("niche") or "General",
                    "url": it.get("url") or "",
                    "item_type": it.get("item_type") or "folder",
                    "keywords": it.get("keywords") or "",
                    "is_ai_video": bool(it.get("is_ai_video")),
                }
                fp = _fingerprint(content_fields)
                if prev_state["portfolio_items"].get(iid_str) != fp:
                    changed_portfolio.append({"id": iid, **content_fields})
                    next_state["portfolio_items"][iid_str] = fp

            for prev_iid_str in list(prev_state["portfolio_items"].keys()):
                if prev_iid_str not in seen_port_ids:
                    try:
                        prev_iid = int(prev_iid_str)
                    except ValueError:
                        next_state["portfolio_items"].pop(prev_iid_str, None)
                        continue
                    if get_portfolio_item(prev_iid) is None:
                        deleted_portfolio_ids.append(prev_iid)
                        next_state["portfolio_items"].pop(prev_iid_str, None)

        # 4. Delta Rejected Jobs
        raw_rejected = list_rejected_jobs(stage="all", limit=200)
        changed_rejected: list[dict[str, Any]] = []
        seen_rej_ids: set[str] = set()
        for r in raw_rejected:
            rjid = str(r["job_id"])
            seen_rej_ids.add(rjid)
            content_fields = {
                "title": r.get("title") or "Untitled Job",
                "budget": r.get("budget_text") or "",
                "country": r.get("country") or "Unknown",
                "connects": r.get("connects_required"),
                "reject_stage": _STAGE_LABELS.get(str(r.get("stage") or ""), str(r.get("stage") or "Stage 1")),
                "reject_reason": r.get("reject_reason") or "Rejected",
                "details_url": r.get("details_url") or "",
            }
            fp = _fingerprint(content_fields)
            if prev_state["rejected_jobs"].get(rjid) != fp:
                changed_rejected.append(
                    {
                        "job_id": rjid,
                        **content_fields,
                        "rejected_at": r.get("rejected_at") or datetime.now(timezone.utc).isoformat(),
                    }
                )
                next_state["rejected_jobs"][rjid] = fp

        deleted_rejected_ids: list[str] = []
        for prev_rjid in list(prev_state["rejected_jobs"].keys()):
            if prev_rjid not in seen_rej_ids and get_rejected_job_by_id(prev_rjid) is None:
                deleted_rejected_ids.append(prev_rjid)
                next_state["rejected_jobs"].pop(prev_rjid, None)

        total_changes = (
            len(changed_jobs)
            + len(deleted_job_ids)
            + len(changed_props)
            + len(deleted_proposal_ids)
            + len(changed_portfolio)
            + len(deleted_portfolio_ids)
            + len(changed_rejected)
            + len(deleted_rejected_ids)
        )
        summary = {
            "jobs": len(changed_jobs),
            "deleted_jobs": len(deleted_job_ids),
            "proposals": len(changed_props),
            "deleted_proposals": len(deleted_proposal_ids),
            "portfolio": len(changed_portfolio),
            "deleted_portfolio": len(deleted_portfolio_ids),
            "rejected": len(changed_rejected),
            "deleted_rejected": len(deleted_rejected_ids),
        }

        if total_changes == 0:
            return None, next_state, summary

        payload: dict[str, Any] = {"display_name": display_name}
        if changed_jobs:
            payload["jobs"] = changed_jobs
        if deleted_job_ids:
            payload["deleted_job_ids"] = deleted_job_ids
        if changed_props:
            payload["proposals"] = changed_props
        if deleted_proposal_ids:
            payload["deleted_proposal_ids"] = deleted_proposal_ids
        if changed_portfolio:
            payload["portfolio_items"] = changed_portfolio
        if deleted_portfolio_ids:
            payload["deleted_portfolio_ids"] = deleted_portfolio_ids
        if changed_rejected:
            payload["rejected_jobs"] = changed_rejected
        if deleted_rejected_ids:
            payload["deleted_rejected_ids"] = deleted_rejected_ids

        # Piggyback pc_status onto push ONLY when state changed or 5-min heartbeat is due
        pc_status = self._get_pc_status()
        hb_fp = _fingerprint({"display_name": display_name, **pc_status})
        now_ep = time.time()
        if (
            hb_fp != next_state["last_heartbeat_fp"]
            or (now_ep - next_state["last_heartbeat_epoch"]) >= HEARTBEAT_INTERVAL_SEC
        ):
            payload["pc_status"] = pc_status
            next_state["last_heartbeat_fp"] = hb_fp
            next_state["last_heartbeat_epoch"] = now_ep

        return payload, next_state, summary

    async def _apply_remote_actions(self, actions: list[dict[str, Any]]) -> tuple[list[int], bool, bool]:
        acked_ids: list[int] = []
        trigger_scan = False
        changed_any = False
        needs_delta_push = False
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
                    needs_delta_push = True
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
                        needs_delta_push = True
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
        return acked_ids, needs_delta_push, needs_heartbeat

    async def _send_single_heartbeat(
        self,
        cfg: Any,
        sync_state: dict[str, Any],
        force: bool = False,
    ) -> tuple[dict[str, Any], bool]:
        """
        Send `POST /api/sync/heartbeat` ONLY when `pc_status` changed or >= 5 min elapsed (or `force=True`).
        Returns `(response_dict, did_write_heartbeat)`.
        """
        display_name = cfg.mcp.org_name or socket.gethostname() or "Windows PC"
        st_payload = self._get_pc_status()
        hb_fp = _fingerprint({"display_name": display_name, **st_payload})
        now_ep = time.time()
        elapsed = now_ep - float(sync_state.get("last_heartbeat_epoch", 0.0) or 0.0)

        should_write = force or (hb_fp != sync_state.get("last_heartbeat_fp", "")) or (elapsed >= HEARTBEAT_INTERVAL_SEC)
        if not should_write:
            return {"ok": True, "skipped": True, "rows_written": 0, "remote_actions": []}, False

        req_payload = {**st_payload, "display_name": display_name}
        res = await asyncio.to_thread(
            _http_json,
            "POST",
            "/api/sync/heartbeat",
            req_payload,
            cfg.cloud_pc_token,
        )
        sync_state["last_heartbeat_fp"] = hb_fp
        sync_state["last_heartbeat_epoch"] = time.time()
        _save_sync_state(sync_state, self._sync_state_path)
        return res, True

    async def poll_and_heartbeat(self, force_heartbeat: bool = False) -> dict[str, Any]:
        """
        Decoupled 30-second background tick (runs even when job scanner is PAUSED):
          - Uses zero-write `GET /api/sync/poll` (0 D1 `rows_written`) whenever pc_status is
            unchanged and < 5 minutes since last heartbeat.
          - Switches to single-row `POST /api/sync/heartbeat` (1 D1 `rows_written`) ONLY when
            scanner_paused / scan_in_progress / next_scan_at / today_api_cost changed,
            or once every 5 minutes (<= 288 writes/day).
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

                sync_state = _load_sync_state(cfg.cloud_user_id, self._sync_state_path)
                hb_res, did_hb = await self._send_single_heartbeat(cfg, sync_state, force=force_heartbeat)
                if did_hb:
                    res = hb_res
                    rows_written = int(res.get("rows_written", 0))
                else:
                    # Strictly 0-write poll for instant remote Pause/Resume/Scan/Rescue
                    res = await asyncio.to_thread(
                        _http_json,
                        "GET",
                        "/api/sync/poll",
                        None,
                        cfg.cloud_pc_token,
                    )
                    rows_written = int(res.get("rows_written", 0))

                actions = res.get("remote_actions") or []
                if actions:
                    acked, needs_delta_push, needs_hb_after = await self._apply_remote_actions(actions)
                    if acked:
                        await asyncio.to_thread(
                            _http_json,
                            "POST",
                            "/api/sync/ack",
                            {"action_ids": acked},
                            cfg.cloud_pc_token,
                        )
                    if needs_delta_push:
                        delta_payload, next_state, _summary = await asyncio.to_thread(
                            self._compute_delta_payload, cfg.cloud_user_id, False
                        )
                        if delta_payload is not None:
                            push_res = await asyncio.to_thread(
                                _http_json,
                                "POST",
                                "/api/sync/push",
                                delta_payload,
                                cfg.cloud_pc_token,
                            )
                            _save_sync_state(next_state, self._sync_state_path)
                            rows_written += int(push_res.get("rows_written", 0))
                    elif needs_hb_after:
                        sync_state = _load_sync_state(cfg.cloud_user_id, self._sync_state_path)
                        hb_after, _ = await self._send_single_heartbeat(cfg, sync_state, force=True)
                        rows_written += int(hb_after.get("rows_written", 0))

                self._last_rows_written = rows_written
                if did_hb or actions:
                    self._last_sync_epoch = time.time()
                    self._last_sync_iso = str(res.get("synced_at") or datetime.now(timezone.utc).isoformat())
                self._last_error = ""
            except Exception as exc:
                self._last_error = str(exc)
            finally:
                self._emit_status()
            return self.get_status()

    async def heartbeat(self, force: bool = False) -> dict[str, Any]:
        """Backward-compatible wrapper around zero-write poll + throttled 5-min heartbeat."""
        return await self.poll_and_heartbeat(force_heartbeat=force)

    async def sync_now(
        self,
        full_snapshot: bool = True,
        include_portfolio: bool = True,
    ) -> dict[str, Any]:
        """
        Delta-only push to Cloud Hub:
          - Computes row fingerprints against `sync_state.json`.
          - If 0 rows changed and 0 deletions exist, SKIPS `POST /api/sync/push` completely
            and runs zero-write `GET /api/sync/poll` (or throttled heartbeat if due).
        """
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

                delta_payload, next_state, summary = await asyncio.to_thread(
                    self._compute_delta_payload,
                    cfg.cloud_user_id,
                    include_portfolio or full_snapshot,
                )

                rows_written = 0
                pushed = False
                if delta_payload is not None:
                    res = await asyncio.to_thread(
                        _http_json,
                        "POST",
                        "/api/sync/push",
                        delta_payload,
                        cfg.cloud_pc_token,
                    )
                    _save_sync_state(next_state, self._sync_state_path)
                    pushed = True
                    rows_written += int(res.get("rows_written", 0))
                else:
                    # Zero changed rows & zero deletions -> SKIP POST /api/sync/push completely!
                    hb_res, did_hb = await self._send_single_heartbeat(cfg, next_state, force=False)
                    if did_hb:
                        res = hb_res
                        rows_written += int(res.get("rows_written", 0))
                    else:
                        res = await asyncio.to_thread(
                            _http_json,
                            "GET",
                            "/api/sync/poll",
                            None,
                            cfg.cloud_pc_token,
                        )

                actions = res.get("remote_actions") or []
                acked: list[int] = []
                if actions:
                    acked, needs_delta_push, needs_hb_after = await self._apply_remote_actions(actions)
                    if acked:
                        await asyncio.to_thread(
                            _http_json,
                            "POST",
                            "/api/sync/ack",
                            {"action_ids": acked},
                            cfg.cloud_pc_token,
                        )
                    if needs_delta_push:
                        follow_payload, follow_state, _ = await asyncio.to_thread(
                            self._compute_delta_payload, cfg.cloud_user_id, False
                        )
                        if follow_payload is not None:
                            follow_res = await asyncio.to_thread(
                                _http_json,
                                "POST",
                                "/api/sync/push",
                                follow_payload,
                                cfg.cloud_pc_token,
                            )
                            _save_sync_state(follow_state, self._sync_state_path)
                            rows_written += int(follow_res.get("rows_written", 0))
                    elif needs_hb_after:
                        cur_state = _load_sync_state(cfg.cloud_user_id, self._sync_state_path)
                        hb_after, _ = await self._send_single_heartbeat(cfg, cur_state, force=True)
                        rows_written += int(hb_after.get("rows_written", 0))

                self._last_sync_epoch = time.time()
                self._last_sync_iso = str(res.get("synced_at") or datetime.now(timezone.utc).isoformat())
                self._last_error = ""
                self._last_rows_written = rows_written
                self._last_counts = {
                    "jobs": summary["jobs"] if pushed else 0,
                    "proposals": summary["proposals"] if pushed else 0,
                    "portfolio": summary["portfolio"] if pushed else 0,
                    "rejected": summary["rejected"] if pushed else 0,
                    "remote_actions": len(acked),
                    "skipped_push": 0 if pushed else 1,
                }
            except Exception as exc:
                self._last_error = str(exc)
            finally:
                self._is_syncing = False
                self._emit_status()
            return self.get_status()

    def trigger_push_async(self, full_snapshot: bool = False, include_portfolio: bool = False) -> None:
        """Fire-and-forget delta background push to Cloud Hub after local changes."""
        if not load_config().cloud_sync_enabled:
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.sync_now(full_snapshot=full_snapshot, include_portfolio=include_portfolio))
        except RuntimeError:
            pass

    def trigger_heartbeat_async(self, force: bool = False) -> None:
        """Fire-and-forget throttled heartbeat (only writes if state actually changed or >= 5 min)."""
        if not load_config().cloud_sync_enabled:
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.poll_and_heartbeat(force_heartbeat=force))
        except RuntimeError:
            pass
