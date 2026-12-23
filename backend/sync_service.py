"""
Phase 2 Sync Service for Ash Upwork Job Hunter ($0 API Cost).

Responsibilities:
  1. 15-Minute Proposal Status Tracker (`sync_proposals_status`):
     - Polls active/recent proposals via Upwork MCP (read-only!).
     - Detects status transitions (`sent` -> `viewed` -> `message_received` -> `hired` / `declined`).
     - Fires native Windows Toast + SSE `proposal_status_changed` (plays Upwork chime + in-app toast).
     - Automatically captures newly hired jobs into `hired_jobs`.
  2. 24-Hour Daily Upwork & Conversation Sync (`run_daily_sync`):
     - Rate-limit-safe paced sync with live SSE progress updates.
     - Syncs proposals, hired contracts (cross-matched with local proposals & jobs), and recent
       conversation threads.
     - Runs 100% local regex link extraction ($0 API cost) over the user's OWN sent messages
       for Drive, YouTube, Frame.io, Vimeo, Dropbox, and Loom links -> `past_work_links`.
     - Extracts clean, anonymized short writing-style snippets from the user's own replies -> `voice_snippets`.

Hard Safety Rule:
  - Strictly read-only Upwork MCP calls ONLY. NEVER submits proposals, accepts offers, or sends messages.
"""
from __future__ import annotations

import asyncio
import hashlib
import re
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from backend.database import (
    find_proposal_by_job,
    get_job_by_id,
    get_usage_summary,
    upsert_hired_job,
    upsert_past_work_link,
    upsert_proposal,
    upsert_voice_snippet,
)
from backend.filters import BD_TZ
from backend.notifications import build_focus_protocol_url, send_windows_toast
from backend.training_engine import (
    anonymize_voice_snippet,
    extract_submission_links_from_message,
    infer_niche_and_keywords,
)
from backend.upwork_client import UpworkMcpManager

STATUS_LABELS = {
    "sent": "Sent",
    "viewed": "Viewed by Client",
    "message_received": "Message Received",
    "hired": "Hired",
    "declined": "Declined / Archived",
}


def _now_bd_label() -> str:
    now_bd = datetime.now(timezone.utc).astimezone(BD_TZ)
    h12 = now_bd.hour % 12 or 12
    ampm = "AM" if now_bd.hour < 12 else "PM"
    return f"{h12}:{now_bd.minute:02d} {ampm} (BD)"


class Phase2SyncService:
    def __init__(
        self,
        mcp_manager: UpworkMcpManager,
        broadcast_event: Callable[[str, dict[str, Any]], None],
        cloud_sync: Any = None,
    ):
        self.mcp = mcp_manager
        self.broadcast = broadcast_event
        self.cloud_sync = cloud_sync
        self._proposal_lock = asyncio.Lock()
        self._daily_lock = asyncio.Lock()

        self._proposal_sync_state: dict[str, Any] = {
            "is_syncing": False,
            "last_checked_bd": "",
            "note": "",
            "last_changes": 0,
        }
        self._daily_sync_state: dict[str, Any] = {
            "is_syncing": False,
            "progress_pct": 0,
            "step_label": "Idle",
            "last_sync_at_bd": "",
            "last_summary": {},
            "note": "",
        }

    def get_sync_state(self) -> dict[str, Any]:
        return {
            "proposals": dict(self._proposal_sync_state),
            "daily": dict(self._daily_sync_state),
        }

    def _emit_progress(self, pct: int, label: str, note: str = "") -> None:
        self._daily_sync_state["progress_pct"] = max(0, min(100, int(pct)))
        self._daily_sync_state["step_label"] = label
        if note:
            self._daily_sync_state["note"] = note
        self.broadcast("sync_progress", self.get_sync_state())

    def capture_hired_from_proposal(self, prop: dict[str, Any]) -> dict[str, Any]:
        """Cross-match a hired proposal with local `jobs` table and persist to `hired_jobs`."""
        jid = prop.get("job_id") or ""
        local_job = get_job_by_id(jid) if jid else None
        job_title = prop.get("job_title") or (local_job.get("title") if local_job else "Hired Upwork Job")
        cover_letter = (prop.get("cover_letter_sent") or "").strip() or (
            (local_job.get("cover_letter") or "").strip() if local_job else ""
        )
        portfolio_links = (prop.get("portfolio_used") or "").strip()
        if not portfolio_links and cover_letter:
            links = extract_submission_links_from_message(cover_letter)
            portfolio_links = "\n".join(x["url"] for x in links)

        niche, keywords = infer_niche_and_keywords(
            job_title,
            (local_job.get("description") if local_job else "") + " " + cover_letter,
            preferred_niche=(local_job.get("niche") if local_job else ""),
        )
        return upsert_hired_job(
            {
                "contract_id": f"prop_{prop.get('proposal_id') or jid}",
                "job_id": jid,
                "job_title": job_title,
                "niche": niche,
                "keywords": keywords,
                "client_name": prop.get("client_name") or (local_job.get("client_name") if local_job else ""),
                "client_country": local_job.get("country", "") if local_job else "",
                "budget_or_rate": prop.get("budget_or_rate") or (local_job.get("budget_text") if local_job else ""),
                "cover_letter_sent": cover_letter,
                "portfolio_links_used": portfolio_links,
                "hired_at": prop.get("updated_at") or datetime.now(timezone.utc).isoformat(),
                "source": prop.get("source") or "mcp",
                "raw_payload": prop.get("raw_payload") or {},
            }
        )

    def _enrich_and_save_contract(self, contract: dict[str, Any]) -> dict[str, Any]:
        """Cross-match an Upwork MCP contract against local `proposals` and `jobs`."""
        jid = contract.get("job_id") or ""
        jtitle = contract.get("job_title") or ""
        local_job = get_job_by_id(jid) if jid else None
        local_prop = find_proposal_by_job(job_id=jid, job_title=jtitle)

        cover_letter = ""
        portfolio_links = ""
        if local_prop:
            cover_letter = (local_prop.get("cover_letter_sent") or "").strip()
            portfolio_links = (local_prop.get("portfolio_used") or "").strip()
        if not cover_letter and local_job:
            cover_letter = (local_job.get("cover_letter") or "").strip()
        if not portfolio_links and cover_letter:
            links = extract_submission_links_from_message(cover_letter)
            portfolio_links = "\n".join(x["url"] for x in links)

        niche, keywords = infer_niche_and_keywords(
            jtitle,
            (local_job.get("description") if local_job else "") + " " + cover_letter,
            preferred_niche=(local_job.get("niche") if local_job else ""),
        )
        return upsert_hired_job(
            {
                "contract_id": contract["contract_id"],
                "job_id": jid,
                "job_title": jtitle,
                "niche": niche,
                "keywords": keywords,
                "client_name": contract.get("client_name")
                or (local_prop.get("client_name") if local_prop else "")
                or (local_job.get("client_name") if local_job else ""),
                "client_country": contract.get("client_country") or (local_job.get("country") if local_job else ""),
                "budget_or_rate": contract.get("budget_or_rate") or (local_job.get("budget_text") if local_job else ""),
                "cover_letter_sent": cover_letter,
                "portfolio_links_used": portfolio_links,
                "hired_at": contract.get("hired_at") or datetime.now(timezone.utc).isoformat(),
                "source": contract.get("source") or "mcp",
                "raw_payload": contract.get("raw_payload") or {},
            }
        )

    def _notify_proposal_transition(
        self, prop: dict[str, Any], old_status: str, new_status: str
    ) -> None:
        old_lbl = STATUS_LABELS.get(old_status, old_status.title())
        new_lbl = STATUS_LABELS.get(new_status, new_status.title())
        title = prop.get("job_title") or "Upwork Proposal"

        if new_status == "hired":
            toast_title = "You Got Hired on Upwork!"
            toast_msg = f"{title} — Winning proposal captured into Training Center."
        elif new_status == "message_received":
            toast_title = "Client Message Received"
            toast_msg = f"{title} ({old_lbl} -> {new_lbl})"
        elif new_status == "viewed":
            toast_title = "Proposal Viewed by Client"
            toast_msg = f"{title} ({old_lbl} -> {new_lbl})"
        else:
            toast_title = f"Proposal Status: {new_lbl}"
            toast_msg = f"{title} ({old_lbl} -> {new_lbl})"

        send_windows_toast(
            toast_title,
            toast_msg,
            launch_url=build_focus_protocol_url(tab="proposals"),
            action_label="Open Proposals",
            action_url=build_focus_protocol_url(tab="proposals"),
            play_sound=True,
        )
        self.broadcast(
            "proposal_status_changed",
            {
                "proposal": prop,
                "old_status": old_status,
                "new_status": new_status,
                "title": toast_title,
                "message": toast_msg,
                "native_sound_handled": True,
                "usage": get_usage_summary(),
            },
        )

    async def sync_proposals_status(self, silent_if_disconnected: bool = False) -> dict[str, Any]:
        """15-minute background poll + manual Refresh Status button."""
        if self._proposal_lock.locked():
            return {"status": "already_running", "message": "Proposal status refresh already running."}

        async with self._proposal_lock:
            self._proposal_sync_state["is_syncing"] = True
            self.broadcast("sync_progress", self.get_sync_state())

            summary: dict[str, Any] = {
                "synced_count": 0,
                "changes": [],
                "newly_hired": 0,
                "note": "",
                "checked_at_bd": _now_bd_label(),
            }
            try:
                mcp_st = self.mcp.get_status()
                if silent_if_disconnected and mcp_st["status"] != "connected":
                    summary["note"] = "Skipped background poll (Upwork MCP not connected)."
                    return summary

                proposals, note = await self.mcp.list_proposals(limit=50)
                if note:
                    summary["note"] = note

                for raw_prop in proposals:
                    saved, prev_status, changed = upsert_proposal(raw_prop)
                    summary["synced_count"] += 1
                    if changed and prev_status is not None:
                        new_status = saved.get("status", "sent")
                        summary["changes"].append(
                            {
                                "proposal_id": saved.get("proposal_id"),
                                "job_title": saved.get("job_title"),
                                "from": prev_status,
                                "to": new_status,
                            }
                        )
                        self._notify_proposal_transition(saved, prev_status, new_status)
                        if new_status == "hired":
                            self.capture_hired_from_proposal(saved)
                            summary["newly_hired"] += 1
                    elif saved.get("status") == "hired":
                        self.capture_hired_from_proposal(saved)

                self._proposal_sync_state["last_checked_bd"] = summary["checked_at_bd"]
                self._proposal_sync_state["note"] = summary["note"]
                self._proposal_sync_state["last_changes"] = len(summary["changes"])
            except Exception as exc:
                summary["note"] = f"Proposal sync note: {exc}"
                self._proposal_sync_state["note"] = summary["note"]
            finally:
                self._proposal_sync_state["is_syncing"] = False
                self.broadcast(
                    "sync_progress",
                    {**self.get_sync_state(), "usage": get_usage_summary()},
                )
                if self.cloud_sync is not None and summary["synced_count"] > 0:
                    self.cloud_sync.trigger_push_async(full_snapshot=True)
            return summary

    async def run_daily_sync(self, silent_if_disconnected: bool = False) -> dict[str, Any]:
        """
        Daily Account & Conversation Sync (24-hour schedule + manual button):
          1. Sync proposals & statuses
          2. Sync active & past hired contracts -> `hired_jobs`
          3. Fetch recent message rooms & user's own sent messages (rate-limit-safe pacing)
          4. Locally extract submission links ($0 API cost) -> `past_work_links`
          5. Locally extract clean anonymized voice snippets ($0 API cost) -> `voice_snippets`
        """
        if self._daily_lock.locked():
            return {"status": "already_running", "message": "Account & Chat Sync is already running."}

        async with self._daily_lock:
            self._daily_sync_state["is_syncing"] = True
            self._daily_sync_state["note"] = ""
            self._emit_progress(5, "Starting Upwork Account & Chat Sync...")

            summary: dict[str, Any] = {
                "proposals_synced": 0,
                "proposal_changes": 0,
                "contracts_synced": 0,
                "rooms_scanned": 0,
                "messages_scanned": 0,
                "links_extracted_new": 0,
                "links_total_seen": 0,
                "voice_snippets_new": 0,
                "notes": [],
                "synced_at_bd": "",
            }

            try:
                mcp_st = self.mcp.get_status()
                if silent_if_disconnected and mcp_st["status"] != "connected":
                    summary["notes"].append("Skipped daily sync (Upwork MCP not connected).")
                    return summary

                if mcp_st["status"] != "connected":
                    ok = await self.mcp.ensure_connected()
                    if not ok:
                        msg = self.mcp.get_status().get("error") or "Upwork MCP is not connected."
                        summary["notes"].append(msg)
                        self._emit_progress(0, "Sync paused — connect Upwork MCP first", msg)
                        return summary

                # Step 1: Proposals
                self._emit_progress(15, "Syncing submitted proposals & statuses...")
                prop_res = await self.sync_proposals_status(silent_if_disconnected=False)
                summary["proposals_synced"] = int(prop_res.get("synced_count", 0))
                summary["proposal_changes"] = len(prop_res.get("changes", []))
                if prop_res.get("note"):
                    summary["notes"].append(prop_res["note"])

                await asyncio.sleep(0.35)

                # Step 2: Hired Contracts
                self._emit_progress(35, "Collecting active & past hired contracts...")
                contracts, contract_note = await self.mcp.list_contracts(limit=50)
                if contract_note:
                    summary["notes"].append(contract_note)
                for contract in contracts:
                    self._enrich_and_save_contract(contract)
                    summary["contracts_synced"] += 1

                await asyncio.sleep(0.35)

                # Step 3: Recent Conversation Threads (Read-Only + Local $0 Regex Extraction)
                self._emit_progress(50, "Fetching recent Upwork conversation threads...")
                rooms, room_note = await self.mcp.list_message_rooms(limit=25)
                if room_note:
                    summary["notes"].append(room_note)

                total_rooms = max(1, len(rooms))
                for idx, room in enumerate(rooms, start=1):
                    pct = 50 + int((idx / total_rooms) * 45)
                    r_title = room.get("job_title") or room.get("client_name") or f"Thread {idx}"
                    self._emit_progress(pct, f"Extracting past-work links ({idx}/{len(rooms)}): {r_title[:38]}...")

                    messages = await self.mcp.get_room_messages(room["room_id"], limit=35)
                    summary["rooms_scanned"] += 1
                    summary["messages_scanned"] += len(messages)

                    for msg in messages:
                        if not msg.get("is_from_user"):
                            continue
                        txt = msg.get("text") or ""
                        if not txt.strip():
                            continue

                        # 100% local regex link extraction ($0 API cost)
                        links = extract_submission_links_from_message(txt)
                        for link in links:
                            niche, keywords = infer_niche_and_keywords(
                                room.get("job_title") or "",
                                f"{txt} {link.get('context_snippet', '')}",
                            )
                            is_ai = bool(re.search(r"\b(ai\s+video|veo|higgsfield|heygen|ai\s+ad|ai\s+commercial)\b", f"{room.get('job_title', '')} {txt}", re.I))
                            _, created = upsert_past_work_link(
                                {
                                    "url": link["url"],
                                    "platform": link["platform"],
                                    "title": room.get("job_title") or f"{link['platform'].title()} Past Work",
                                    "job_title": room.get("job_title") or "",
                                    "client_name": room.get("client_name") or "",
                                    "niche": niche,
                                    "keywords": keywords,
                                    "context_snippet": link["context_snippet"],
                                    "room_id": room.get("room_id") or "",
                                    "shared_at": msg.get("sent_at") or room.get("last_message_at") or "",
                                    "is_ai_video": is_ai,
                                }
                            )
                            summary["links_total_seen"] += 1
                            if created:
                                summary["links_extracted_new"] += 1

                        # Local anonymized writing-style snippet capture ($0 API cost)
                        snippet = anonymize_voice_snippet(txt)
                        if snippet:
                            shash = hashlib.sha256(snippet.lower().encode("utf-8")).hexdigest()[:24]
                            niche, _ = infer_niche_and_keywords(room.get("job_title") or "", snippet)
                            if upsert_voice_snippet(shash, snippet, niche=niche, source_context=room.get("job_title") or "Chat reply"):
                                summary["voice_snippets_new"] += 1

                    # Rate-limit-safe pacing between Upwork room fetches
                    await asyncio.sleep(0.35)

                summary["synced_at_bd"] = _now_bd_label()
                self._daily_sync_state["last_sync_at_bd"] = summary["synced_at_bd"]
                self._daily_sync_state["last_summary"] = summary
                self._daily_sync_state["note"] = " | ".join(summary["notes"]) if summary["notes"] else ""
                self._emit_progress(
                    100,
                    f"Sync complete ({summary['synced_at_bd']}): {summary['proposals_synced']} proposals, "
                    f"{summary['contracts_synced']} hired, {summary['links_extracted_new']} new work links",
                )
            except Exception as exc:
                summary["notes"].append(str(exc))
                self._daily_sync_state["note"] = str(exc)
                self._emit_progress(0, f"Sync error: {exc}", str(exc))
            finally:
                self._daily_sync_state["is_syncing"] = False
                self.broadcast(
                    "daily_sync_complete",
                    {
                        "summary": summary,
                        "sync_state": self.get_sync_state(),
                        "usage": get_usage_summary(),
                    },
                )
            return summary
