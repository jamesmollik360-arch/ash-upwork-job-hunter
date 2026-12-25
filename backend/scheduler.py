"""
Local-First Job Hunting Pipeline & APScheduler Orchestrator.

Pipeline Flow:
  Step A (Local $0): Fetch candidate jobs from Upwork MCP (`org_uid="1951367914931166134"`,
                     searches: title="video" & title="editor", sorted by recency).
                     Deduplicate against SQLite BEFORE calling `action="get"`.
  Step B (Local $0): Stage 1 Deterministic Hard-Reject Filter -> log to rejected_jobs.
  Step C (Local $0): Stage 2 Deterministic Warning Flag Detector.
  Step D (Gemini):   Stage 3 Gemini API Analysis & Proposal Generation ONLY for jobs
                     passing Stage 1 -> save to jobs or rejected_jobs (gemini_stage3).
"""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from backend.config_manager import load_config, save_config
from backend.database import (
    delete_rejected_job,
    get_job_by_id,
    get_rejected_job_by_id,
    get_usage_summary,
    is_job_seen,
    save_passing_job,
    save_rejected_job,
    update_job_description,
)
from backend.filters import (
    BD_TZ,
    build_apply_url,
    build_details_url,
    classify_job_category,
    exact_job_id,
    is_description_truncated,
    normalize_category_label,
    parse_utc_datetime,
    stage1_hard_reject,
    stage2_detect_warnings,
)
from backend.gemini_service import analyze_job_with_gemini
from backend.notifications import notify_new_matching_jobs, notify_rescued_job_ready
from backend.upwork_client import (
    UpworkMcpManager,
    get_sample_demo_jobs,
    merge_job_records,
    normalize_upwork_job,
)

SEARCH_TITLES = ("video", "editor")


class ScanOrchestrator:
    def __init__(
        self,
        mcp_manager: UpworkMcpManager,
        broadcast_event: Callable[[str, dict[str, Any]], None],
        sync_service: Any = None,
        cloud_sync: Any = None,
    ):
        self.mcp = mcp_manager
        self.broadcast = broadcast_event
        self.sync_service = sync_service
        self.cloud_sync = cloud_sync
        self.scheduler = AsyncIOScheduler(timezone="UTC")
        self._scan_lock = asyncio.Lock()
        self._is_scanning = False
        self._scan_mode = ""
        self._scan_message = "Idle"
        self._last_scan_at_bd = ""
        self._last_scan_summary: dict[str, Any] = {}
        self._paused_at_epoch: float = time.time() if load_config().scheduler_paused else 0.0
        self._job_id = "nova_recurring_scan"
        self._proposal_poll_job_id = "phase2_proposal_poll_15m"
        self._daily_sync_job_id = "phase2_daily_sync_24h"
        self._cloud_poll_job_id = "v140_cloud_heartbeat_30s"

    def start(self) -> None:
        cfg = load_config()
        interval_min = max(1, int(cfg.scan_interval_minutes or 10))
        if not self.scheduler.running:
            self.scheduler.add_job(
                self._scheduled_tick,
                trigger=IntervalTrigger(minutes=interval_min),
                id=self._job_id,
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                next_run_time=datetime.now(timezone.utc) + timedelta(minutes=interval_min),
            )
            if self.sync_service is not None:
                # Phase 2: 15-minute Proposal Status Polling (read-only)
                self.scheduler.add_job(
                    self._proposal_poll_tick,
                    trigger=IntervalTrigger(minutes=15),
                    id=self._proposal_poll_job_id,
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    next_run_time=datetime.now(timezone.utc) + timedelta(minutes=15),
                )
                # Phase 2: 24-hour Daily Account & Conversation Sync (read-only)
                self.scheduler.add_job(
                    self._daily_sync_tick,
                    trigger=IntervalTrigger(hours=24),
                    id=self._daily_sync_job_id,
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    next_run_time=datetime.now(timezone.utc) + timedelta(hours=24),
                )
            if self.cloud_sync is not None:
                # Decoupled 30-second zero-write poll + 5-min throttled heartbeat (runs even when scanner is PAUSED)
                self.scheduler.add_job(
                    self._cloud_poll_tick,
                    trigger=IntervalTrigger(seconds=30),
                    id=self._cloud_poll_job_id,
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    next_run_time=datetime.now(timezone.utc) + timedelta(seconds=10),
                )
            self.scheduler.start()
            if cfg.scheduler_paused:
                self.scheduler.pause_job(self._job_id)

    async def _cloud_poll_tick(self) -> None:
        if self.cloud_sync is not None:
            await self.cloud_sync.poll_and_heartbeat(force_heartbeat=False)

    async def _proposal_poll_tick(self) -> None:
        if self.sync_service is not None:
            await self.sync_service.sync_proposals_status(silent_if_disconnected=True)

    async def _daily_sync_tick(self) -> None:
        if self.sync_service is not None:
            await self.sync_service.run_daily_sync(silent_if_disconnected=True)

    def stop(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def get_scheduler_state(self) -> dict[str, Any]:
        cfg = load_config()
        job = self.scheduler.get_job(self._job_id) if self.scheduler.running else None
        next_run_iso = None
        seconds_remaining: Optional[int] = None
        if job and job.next_run_time and not cfg.scheduler_paused:
            next_run_iso = job.next_run_time.astimezone(timezone.utc).isoformat()
            diff = (job.next_run_time.astimezone(timezone.utc) - datetime.now(timezone.utc)).total_seconds()
            seconds_remaining = max(0, int(diff))
        return {
            "paused": bool(cfg.scheduler_paused),
            "interval_minutes": int(cfg.scan_interval_minutes or 10),
            "next_run_utc": next_run_iso,
            "seconds_remaining": seconds_remaining,
            "is_scanning": self._is_scanning,
            "scan_mode": self._scan_mode,
            "scan_message": self._scan_message,
            "last_scan_at_bd": self._last_scan_at_bd,
            "last_scan_summary": self._last_scan_summary,
        }

    def get_paused_minutes(self) -> float:
        if self._paused_at_epoch <= 0:
            return 0.0
        return max(0.0, (time.time() - self._paused_at_epoch) / 60.0)

    def set_paused(self, paused: bool, notify_cloud: bool = True) -> dict[str, Any]:
        cfg = load_config()
        cfg.scheduler_paused = paused
        save_config(cfg)
        self._paused_at_epoch = time.time() if paused else 0.0
        if self.scheduler.running and self.scheduler.get_job(self._job_id):
            if paused:
                self.scheduler.pause_job(self._job_id)
            else:
                self.scheduler.resume_job(self._job_id)
                self.scheduler.modify_job(
                    self._job_id,
                    next_run_time=datetime.now(timezone.utc) + timedelta(minutes=cfg.scan_interval_minutes),
                )
        state = self.get_scheduler_state()
        self.broadcast("scheduler_state", state)
        if notify_cloud and self.cloud_sync is not None:
            self.cloud_sync.trigger_heartbeat_async()
        return state

    def reset_countdown(self) -> None:
        cfg = load_config()
        if self.scheduler.running and self.scheduler.get_job(self._job_id) and not cfg.scheduler_paused:
            self.scheduler.modify_job(
                self._job_id,
                next_run_time=datetime.now(timezone.utc) + timedelta(minutes=cfg.scan_interval_minutes),
            )

    async def _scheduled_tick(self) -> None:
        cfg = load_config()
        if cfg.scheduler_paused:
            return
        # Only auto-scan if Upwork MCP is connected (or has cached mcp-remote / stdio config)
        status = self.mcp.get_status()
        if status["status"] not in ("connected", "error") and not status.get("has_cached_auth") and not status.get("command"):
            self._scan_message = "Waiting for Upwork MCP connection"
            self.broadcast("scheduler_state", self.get_scheduler_state())
            return
        await self.run_scan(mode="recurring")

    async def run_scan(self, mode: str = "manual") -> dict[str, Any]:
        """
        Run a scan:
          - mode='recurring' or 'manual': limit=5 for "video" and limit=5 for "editor"
          - mode='backfill': paginate both "video" and "editor" over the last 5 hours
          - mode='demo': run sample test jobs through full Stage 1 -> Stage 2 -> Stage 3 pipeline
        """
        if self._scan_lock.locked():
            return {"status": "already_running", "message": "A scan is already in progress."}

        async with self._scan_lock:
            self._is_scanning = True
            self._scan_mode = mode
            self._scan_message = (
                "Running 5-hour backfill..."
                if mode == "backfill"
                else ("Running demo test batch..." if mode == "demo" else "Scanning Upwork (video & editor)...")
            )
            self.broadcast("scheduler_state", self.get_scheduler_state())
            if self.cloud_sync is not None and mode in ("manual", "backfill"):
                self.cloud_sync.trigger_heartbeat_async()

            stats: dict[str, Any] = {
                "mode": mode,
                "fetched_candidates": 0,
                "skipped_seen": 0,
                "rejected_stage1": 0,
                "rejected_stage3": 0,
                "passed_new": 0,
                "errors": [],
                "new_job_ids": [],
            }

            try:
                if mode == "demo":
                    candidates = get_sample_demo_jobs()
                    stats["fetched_candidates"] = len(candidates)
                    await self._process_candidates(candidates, stats, fetch_details=False, allow_reprocess_demo=True)
                elif mode == "backfill":
                    candidates = await self._fetch_backfill_candidates(hours=5)
                    stats["fetched_candidates"] = len(candidates)
                    await self._process_candidates(candidates, stats, fetch_details=True)
                else:
                    candidates = await self._fetch_recent_candidates(limit_per_query=5)
                    stats["fetched_candidates"] = len(candidates)
                    await self._process_candidates(candidates, stats, fetch_details=True)

                # Refresh connects balance quietly
                if mode != "demo":
                    await self.mcp.refresh_connects_balance()

                now_bd = datetime.now(timezone.utc).astimezone(BD_TZ)
                h12 = now_bd.hour % 12 or 12
                ampm = "AM" if now_bd.hour < 12 else "PM"
                self._last_scan_at_bd = f"{h12}:{now_bd.minute:02d} {ampm} (BD)"

                if stats["passed_new"] > 0:
                    self._scan_message = (
                        f"Found {stats['passed_new']} passing job(s) | "
                        f"Local rejects: {stats['rejected_stage1']} | AI rejects: {stats['rejected_stage3']}"
                    )
                else:
                    self._scan_message = (
                        f"নতুন কিছু নেই ({self._last_scan_at_bd} চেক) | "
                        f"Skipped: {stats['skipped_seen']}, Local rejects: {stats['rejected_stage1']}"
                    )

                self._last_scan_summary = stats
                self.reset_countdown()
            except Exception as exc:
                stats["errors"].append(str(exc))
                self._scan_message = f"Scan error: {exc}"
                self._last_scan_summary = stats
            finally:
                self._is_scanning = False
                self._scan_mode = ""
                self.broadcast("scan_complete", {
                    "summary": stats,
                    "scheduler": self.get_scheduler_state(),
                    "usage": get_usage_summary(),
                    "mcp": self.mcp.get_status(),
                })
                if self.cloud_sync is not None:
                    self.cloud_sync.trigger_push_async(full_snapshot=False, include_portfolio=False)
            return stats

    async def _fetch_recent_candidates(self, limit_per_query: int = 5) -> list[dict[str, Any]]:
        seen_batch: dict[str, dict[str, Any]] = {}
        for title in SEARCH_TITLES:
            self._scan_message = f"Searching Upwork for '{title}' (latest {limit_per_query})..."
            self.broadcast("scheduler_state", self.get_scheduler_state())
            items, _ = await self.mcp.search_jobs(title=title, limit=limit_per_query, offset=0)
            for item in items:
                jid = item["job_id"]
                if jid not in seen_batch:
                    seen_batch[jid] = item
        return list(seen_batch.values())

    async def _fetch_backfill_candidates(self, hours: int = 5) -> list[dict[str, Any]]:
        cutoff_utc = datetime.now(timezone.utc) - timedelta(hours=hours)
        seen_batch: dict[str, dict[str, Any]] = {}
        page_size = 10  # Official Upwork MCP find_jobs max limit is 10
        max_pages = 12

        for title in SEARCH_TITLES:
            offset = 0
            cursor: Optional[str] = None
            for page in range(max_pages):
                self._scan_message = f"5-Hour Backfill: '{title}' page {page + 1}..."
                self.broadcast("scheduler_state", self.get_scheduler_state())
                items, next_cursor = await self.mcp.search_jobs(
                    title=title, limit=page_size, offset=offset, cursor=cursor
                )
                if not items:
                    break

                reached_older = False
                for item in items:
                    posted_dt = parse_utc_datetime(item.get("posted_at_utc"))
                    if posted_dt and posted_dt < cutoff_utc:
                        reached_older = True
                        continue
                    jid = item["job_id"]
                    if jid not in seen_batch:
                        seen_batch[jid] = item

                if reached_older or len(items) < page_size:
                    break

                if next_cursor:
                    cursor = next_cursor
                else:
                    offset += page_size

        return list(seen_batch.values())

    async def _process_candidates(
        self,
        candidates: list[dict[str, Any]],
        stats: dict[str, Any],
        fetch_details: bool = True,
        allow_reprocess_demo: bool = False,
    ) -> None:
        cfg = load_config()
        has_gemini_key = bool((cfg.gemini_api_key or "").strip())
        newly_saved_jobs: list[dict[str, Any]] = []

        for idx, cand in enumerate(candidates, start=1):
            job_id = cand["job_id"]

            # 1. Deduplication BEFORE calling action="get"
            if not allow_reprocess_demo and is_job_seen(job_id):
                stats["skipped_seen"] += 1
                continue

            job = cand
            if fetch_details:
                self._scan_message = f"Fetching job details ({idx}/{len(candidates)})..."
                self.broadcast("scheduler_state", self.get_scheduler_state())
                try:
                    detailed = await self.mcp.get_job_details(job_id)
                    if detailed:
                        job = merge_job_records(cand, detailed)
                    # Retry once if description still looks truncated from a search preview
                    if is_description_truncated(job.get("description") or ""):
                        await asyncio.sleep(0.6)
                        retry_det = await self.mcp.get_job_details(job_id)
                        if retry_det:
                            job = merge_job_records(job, retry_det)
                except Exception as exc:
                    stats["errors"].append(f"Details fetch failed for {job_id}: {exc}")

            # Ensure exact clean ID & URLs are always preserved
            clean_id = exact_job_id(job.get("job_id") or job_id)
            job["job_id"] = clean_id
            job["apply_url"] = build_apply_url(clean_id)
            job["details_url"] = build_details_url(clean_id)

            # Guard against empty/unparsed MCP payloads BEFORE Stage 1/3 so $0 Gemini credits are wasted
            title_clean = str(job.get("title") or "").strip()
            desc_clean = str(job.get("description") or "").strip()
            is_generic_title = (not title_clean) or title_clean.lower() in (
                "untitled upwork job",
                "untitled",
                "none",
                "n/a",
            )
            if is_generic_title and not desc_clean:
                save_rejected_job(
                    job_id=job["job_id"],
                    title=title_clean or "Untitled Upwork Job",
                    details_url=job["details_url"],
                    country=job.get("country") or "Unknown",
                    budget_text=job.get("budget_text") or "",
                    posted_time_bd=job.get("posted_time_bd") or "",
                    stage="local_stage1",
                    reject_reason="Parser Error: Empty MCP payload",
                    raw_payload=job.get("raw_payload"),
                )
                stats["rejected_stage1"] += 1
                continue

            # 2. Stage 1 — Local Deterministic Hard-Reject Filter ($0 Cost)
            is_rej, rej_reason = stage1_hard_reject(job)
            if is_rej:
                save_rejected_job(
                    job_id=job["job_id"],
                    title=job["title"],
                    details_url=job["details_url"],
                    country=job["country"],
                    budget_text=job["budget_text"],
                    posted_time_bd=job["posted_time_bd"],
                    stage="local_stage1",
                    reject_reason=rej_reason,
                    raw_payload=job.get("raw_payload"),
                )
                stats["rejected_stage1"] += 1
                continue

            # 3. Stage 2 — Local Deterministic Warning Flag Detector ($0 Cost)
            local_warnings = stage2_detect_warnings(job)
            job["local_warnings"] = local_warnings

            # 4. Stage 3 — Gemini API Analysis & Proposal Generation
            if not has_gemini_key:
                stats["errors"].append(
                    "Gemini API key missing: Stage 1 & 2 ran locally, but Stage 3 requires a Gemini API key in Settings."
                )
                continue

            self._scan_message = f"Gemini analyzing ({idx}/{len(candidates)}): {job['title'][:45]}..."
            self.broadcast("scheduler_state", self.get_scheduler_state())

            try:
                analysis, usage = await asyncio.to_thread(
                    analyze_job_with_gemini, job, None, None, "", "analyze"
                )
            except Exception as exc:
                stats["errors"].append(f"Gemini error on {job_id}: {exc}")
                continue

            if analysis.is_rejected:
                save_rejected_job(
                    job_id=job["job_id"],
                    title=job["title"],
                    details_url=job["details_url"],
                    country=job["country"],
                    budget_text=job["budget_text"],
                    posted_time_bd=job["posted_time_bd"],
                    stage="gemini_stage3",
                    reject_reason=analysis.reject_reason or "Rejected by Gemini nuanced filter",
                    raw_payload=job.get("raw_payload"),
                )
                stats["rejected_stage3"] += 1
                continue

            job["ai_warnings"] = analysis.extra_warning_flags
            job["bangla_summary_bullets"] = analysis.bangla_summary_bullets
            job["portfolio_note"] = analysis.portfolio_note
            job["cover_letter"] = analysis.cover_letter
            job["screening_answers"] = analysis.screening_answers
            job["category"] = normalize_category_label(analysis.category) or classify_job_category(job)
            job["gemini_model"] = usage["model"]
            job["prompt_tokens"] = usage["prompt_tokens"]
            job["output_tokens"] = usage["output_tokens"]
            job["cached_tokens"] = usage["cached_tokens"]
            job["estimated_cost_usd"] = usage["cost_usd"]
            job["status"] = "new"

            saved_job = save_passing_job(job)
            stats["passed_new"] += 1
            stats["new_job_ids"].append(job["job_id"])
            newly_saved_jobs.append(saved_job)
            self.broadcast(
                "new_job",
                {
                    "job": saved_job,
                    "usage": get_usage_summary(),
                    "native_sound_handled": True,
                },
            )

        # Native Windows Toast + Upwork-style WAV chime (auto-batches if >3 jobs)
        if newly_saved_jobs:
            notify_new_matching_jobs(newly_saved_jobs)

    async def rescue_rejected_job(
        self, job_id: str, trigger_source: str = "desktop"
    ) -> dict[str, Any]:
        """
        Rescue a previously rejected job (from mobile or desktop):
          1. Load cached rejected_jobs payload (and fetch full details via Upwork MCP if description/client info is missing).
          2. Bypass Stage 1 & Stage 2 local filters completely.
          3. Run training_engine.py (local $0 TF-IDF retrieval) -> Gemini Stage 3 (`force_accept=True`).
          4. Save to active `jobs` (flagged `is_rescued=True`), delete from `rejected_jobs`.
          5. Broadcast SSE events, trigger Windows toast + chime + ntfy.sh push ("Rescued Job Ready"),
             and push to Cloud Hub when triggered from desktop.
        """
        clean_id = exact_job_id(job_id)
        if not clean_id:
            raise ValueError("Invalid job_id for rescue.")

        cfg = load_config()
        if not (cfg.gemini_api_key or "").strip():
            raise RuntimeError("Gemini API key is not configured. Add it in Settings first.")

        rej = get_rejected_job_by_id(clean_id)
        job: dict[str, Any] = {}
        if rej:
            raw = rej.get("raw_payload")
            if isinstance(raw, dict) and raw:
                detail_raw = raw.get("get") if isinstance(raw.get("get"), dict) else raw.get("details")
                if isinstance(raw.get("search"), dict) and isinstance(detail_raw, dict):
                    job = merge_job_records(
                        normalize_upwork_job(raw["search"], source="rescued"),
                        normalize_upwork_job(detail_raw, source="rescued"),
                    )
                else:
                    job = normalize_upwork_job(raw, source="rescued")
            if not job.get("title") or str(job.get("title")).strip().lower() in ("untitled", "untitled upwork job"):
                job["title"] = rej.get("title") or job.get("title") or "Upwork Job"
            if not job.get("country") or job.get("country") == "Unknown":
                job["country"] = rej.get("country") or "Unknown"
            if not job.get("budget_text"):
                job["budget_text"] = rej.get("budget_text") or ""
            if not job.get("posted_time_bd"):
                job["posted_time_bd"] = rej.get("posted_time_bd") or ""

        # Fetch full details via Upwork MCP if description is missing/truncated or client metadata is missing
        needs_mcp_fetch = (
            is_description_truncated(job.get("description") or "")
            or (
                job.get("client_payment_verified") is None
                and not str(job.get("client_total_spent_text") or "").strip()
                and job.get("client_hire_rate") is None
            )
        )
        if needs_mcp_fetch:
            try:
                detailed = await self.mcp.get_job_details(clean_id)
                if detailed:
                    job = merge_job_records(job, detailed) if job else detailed
            except Exception as exc:
                if not str(job.get("description") or "").strip():
                    raise RuntimeError(
                        f"Could not fetch full details for ~02{clean_id} via Upwork MCP: {exc}"
                    ) from exc

        job["job_id"] = clean_id
        job["apply_url"] = build_apply_url(clean_id)
        job["details_url"] = build_details_url(clean_id)
        if not str(job.get("title") or "").strip():
            job["title"] = (rej or {}).get("title") or f"Upwork Job ~02{clean_id}"

        title_clean = str(job.get("title") or "").strip()
        desc_clean = str(job.get("description") or "").strip()
        if title_clean.lower() in ("", "untitled", "untitled upwork job") and not desc_clean:
            raise RuntimeError(f"Job ~02{clean_id} has no description available to analyze.")

        # Bypass Stage 1 & Stage 2 local filters — go straight to training_engine.py -> Gemini Stage 3
        job["local_warnings"] = []

        self._scan_message = f"Rescuing & analyzing: {title_clean[:45]}..."
        self.broadcast("scheduler_state", self.get_scheduler_state())

        analysis, usage = await asyncio.to_thread(
            analyze_job_with_gemini,
            job,
            None,
            None,
            "",
            "rescue",
            True,
        )

        job["ai_warnings"] = analysis.extra_warning_flags
        job["bangla_summary_bullets"] = analysis.bangla_summary_bullets
        job["portfolio_note"] = analysis.portfolio_note
        job["cover_letter"] = analysis.cover_letter
        job["screening_answers"] = analysis.screening_answers
        job["gemini_model"] = usage["model"]
        job["prompt_tokens"] = usage["prompt_tokens"]
        job["output_tokens"] = usage["output_tokens"]
        job["cached_tokens"] = usage["cached_tokens"]
        job["estimated_cost_usd"] = usage["cost_usd"]
        job["status"] = "new"
        job["source"] = "rescued"
        job["is_rescued"] = True
        job["category"] = normalize_category_label(analysis.category) or classify_job_category(job)

        saved_job = save_passing_job(job)
        delete_rejected_job(clean_id)

        self._scan_message = f"Rescued job ready: {saved_job.get('title', '')[:45]}"
        self.broadcast("scheduler_state", self.get_scheduler_state())

        usage_summary = get_usage_summary()
        self.broadcast(
            "new_job",
            {
                "job": saved_job,
                "usage": usage_summary,
                "native_sound_handled": True,
                "rescued": True,
            },
        )
        self.broadcast(
            "job_rescued",
            {
                "job_id": clean_id,
                "job": saved_job,
                "usage": usage_summary,
                "source": trigger_source,
            },
        )

        # Fire Windows toast + Upwork WAV chime + ntfy.sh mobile push
        notify_rescued_job_ready(saved_job)

        # Push immediately to Cloud Hub if initiated from Desktop (mobile-initiated sync pushes immediately after ack)
        if trigger_source == "desktop" and self.cloud_sync is not None:
            self.cloud_sync.trigger_push_async(full_snapshot=True)

        return saved_job

    async def repair_truncated_job_description(self, job_id: str) -> dict[str, Any]:
        """Re-fetch full untruncated description via Upwork MCP (`action='get'`) and update only this job."""
        clean_id = exact_job_id(job_id)
        existing = get_job_by_id(clean_id)
        if not existing:
            raise ValueError(f"Job ~02{clean_id} not found.")
        old_desc = str(existing.get("description") or "").strip()
        detailed = await self.mcp.get_job_details(clean_id)
        if not detailed:
            return {"updated": False, "job": existing, "message": "No detail payload returned from Upwork MCP."}
        new_desc = str(detailed.get("description") or "").strip()
        if new_desc and (len(new_desc) > len(old_desc) or (is_description_truncated(old_desc) and not is_description_truncated(new_desc))):
            updated = update_job_description(clean_id, new_desc) or existing
            if self.cloud_sync is not None:
                self.cloud_sync.trigger_push_async(full_snapshot=False, include_portfolio=False)
            self.broadcast("job_updated", {"job": updated, "usage": get_usage_summary()})
            return {"updated": True, "old_len": len(old_desc), "new_len": len(new_desc), "job": updated}
        return {"updated": False, "old_len": len(old_desc), "new_len": len(new_desc), "job": existing}
