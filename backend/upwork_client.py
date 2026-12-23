r"""
Persistent Upwork MCP Client Manager for Nova Upwork Hunter.

Key Windows & AnyIO Architecture:
  - Runs a single dedicated background asyncio worker task that owns the full lifecycle
    (enter + tool calls + exit) of `stdio_client` and `ClientSession`, communicating with
    FastAPI routes via an `asyncio.Queue` of (action, payload, Future) commands.
    This guarantees `anyio` TaskGroups are ALWAYS entered and exited in the exact same task.
  - On Windows, invokes `npx.cmd` directly (resolved via `shutil.which("npx.cmd") or shutil.which("npx")`)
    with `["-y", "mcp-remote", "https://mcp.upwork.com/mcp"]` instead of `cmd /c`, avoiding
    broken stdio streams and orphan processes.
  - Uses `read_timeout_seconds=180.0` on `ClientSession` and a 180s connect timeout so
    interactive browser OAuth login never times out mid-handshake.
  - Captures `mcp-remote` stderr to `%APPDATA%\NovaUpworkHunter\mcp_stderr.log` and includes
    the last 5 lines in UI error messages if a connection fails.
  - Recursively unwraps `BaseExceptionGroup` / `ExceptionGroup` (`.exceptions`) and
    `__cause__` / `__context__` via `_format_exception(exc)` so real root-cause errors
    are always surfaced instead of "unhandled errors in a TaskGroup".
  - Compatible with both `mcp` 2.x (`tool.input_schema`) and `mcp` 1.x (`tool.inputSchema`),
    and matches the live Upwork MCP tool names (`upwork__list_accounts`, `upwork__find_jobs`,
    `upwork__get_freelancer_dashboard`) including nested `params: {...}` payloads.

Hard Safety Guarantees:
  - ONLY invokes read-only job search, job detail, account listing, and dashboard/connects tools.
  - NEVER calls any proposal submission or client messaging tool.
  - NEVER alters exact Upwork job IDs.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import secrets
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

try:
    from mcp.client.streamable_http import (
        create_mcp_http_client,
        streamable_http_client,
    )
except ImportError:
    create_mcp_http_client = None  # type: ignore[assignment]
    from mcp.client.streamable_http import streamablehttp_client as streamable_http_client  # type: ignore[no-redef]

from backend.config_manager import (
    McpConfig,
    OFFICIAL_UPWORK_MCP_URL,
    UpworkAccount,
    clear_legacy_oauth_tokens,
    default_mcp_remote_command,
    load_config,
    save_config,
)
from backend.filters import build_apply_url, build_details_url, exact_job_id, format_bd_time
from backend.paths import get_user_data_dir

CONNECT_TIMEOUT_SECONDS = 180.0
TOOL_TIMEOUT_SECONDS = 60.0
MAX_STDERR_LOG_BYTES = 512 * 1024

# Hard Read-Only Safety Policy (Defense-in-Depth)
# NEVER allow any write/mutating MCP tool or mutating `action` value.
_FORBIDDEN_TOOL_SUBSTRINGS = (
    "submit",
    "apply",
    "send_message",
    "send_reply",
    "reply_message",
    "post_message",
    "create_message",
    "withdraw",
    "accept_offer",
    "decline_offer",
    "respond_to_offer",
    "create_job",
    "post_job",
    "delete",
    "remove",
    "update_",
    "edit_",
    "modify_",
    "cancel_",
    "end_contract",
    "confirm_preview",
    "boost",
    "save_job",
    "upload",
    "hire_",
    "invite_",
    "approve_",
    "dispute_",
    "fund_",
    "pay_",
    "archive_",
)

_FORBIDDEN_ACTION_WORDS = (
    "submit",
    "apply",
    "send",
    "reply",
    "post",
    "create",
    "withdraw",
    "accept",
    "decline",
    "reject",
    "delete",
    "remove",
    "update",
    "edit",
    "modify",
    "cancel",
    "close",
    "end",
    "pause",
    "resume",
    "boost",
    "confirm",
    "respond",
    "upload",
    "archive",
    "mark",
    "save",
    "hire",
    "invite",
    "fund",
    "pay",
    "dispute",
    "approve",
    "write",
)

_ALLOWED_READONLY_ACTIONS = {
    "list",
    "get",
    "search",
    "check",
    "read",
    "fetch",
    "view",
    "summary",
    "details",
    "detail",
    "rooms",
    "list_rooms",
    "threads",
    "list_threads",
    "messages",
    "list_messages",
    "get_messages",
    "attachments",
    "list_attachments",
    "get_attachments",
    "status",
    "history",
    "accounts",
    "info",
    "active",
    "archived",
    "submitted",
    "contracts",
    "proposals",
    "offers",
}


def is_tool_name_read_only_safe(tool_name: str) -> bool:
    nl = (tool_name or "").strip().lower()
    if not nl:
        return False
    return not any(bad in nl for bad in _FORBIDDEN_TOOL_SUBSTRINGS)


def is_action_read_only_safe(action: Optional[str]) -> bool:
    if not action:
        return True
    al = str(action).strip().lower()
    if al in _ALLOWED_READONLY_ACTIONS:
        return True
    if any(bad in al for bad in _FORBIDDEN_ACTION_WORDS):
        return False
    return any(
        al.startswith(prefix)
        for prefix in ("list", "get", "read", "find", "search", "fetch", "check", "view", "show", "inspect")
    )


def assert_read_only_tool_call(
    tool_name: str,
    arguments: Optional[dict[str, Any]] = None,
    tool_obj: Any = None,
) -> None:
    """Enforce hard read-only safety rule before ANY Upwork MCP tool call."""
    if not is_tool_name_read_only_safe(tool_name):
        raise RuntimeError(f"Blocked forbidden mutating MCP tool by safety policy: {tool_name}")

    # Check MCP 2.x tool annotations if provided
    annotations = getattr(tool_obj, "annotations", None)
    if annotations is not None:
        if getattr(annotations, "destructiveHint", False) is True:
            raise RuntimeError(f"Blocked destructive MCP tool by safety policy: {tool_name}")

    args = arguments or {}
    action_val = args.get("action")
    if isinstance(action_val, str) and not is_action_read_only_safe(action_val):
        raise RuntimeError(
            f"Blocked forbidden mutating MCP action '{action_val}' on tool '{tool_name}' by safety policy."
        )
    params = args.get("params")
    if isinstance(params, dict):
        sub_action = params.get("action")
        if isinstance(sub_action, str) and not is_action_read_only_safe(sub_action):
            raise RuntimeError(
                f"Blocked forbidden mutating MCP sub-action '{sub_action}' on tool '{tool_name}' by safety policy."
            )


def get_mcp_stderr_log_path() -> Path:
    return get_user_data_dir() / "mcp_stderr.log"


def get_last_mcp_raw_path() -> Path:
    return get_user_data_dir() / "last_mcp_raw.json"


def get_mcp_tools_cache_path() -> Path:
    return get_user_data_dir() / "mcp_tools_cache.json"


def load_cached_mcp_tool_map() -> dict[str, Any]:
    path = get_mcp_tools_cache_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _extract_action_enum(schema: dict[str, Any]) -> list[str]:
    props = schema.get("properties", {}) if isinstance(schema, dict) else {}
    action_prop = props.get("action")
    if isinstance(action_prop, dict):
        if isinstance(action_prop.get("enum"), list):
            return [str(x) for x in action_prop["enum"]]
        if isinstance(action_prop.get("anyOf"), list):
            vals: list[str] = []
            for opt in action_prop["anyOf"]:
                if isinstance(opt, dict) and isinstance(opt.get("enum"), list):
                    vals.extend(str(x) for x in opt["enum"])
            return vals
    return []


def discover_and_cache_mcp_tools(tools_dict: dict[str, Any]) -> dict[str, Any]:
    """
    Dynamically inspect all tools returned by `session.list_tools()`, categorize
    read-only tools for jobs, proposals, contracts, messages, attachments, accounts,
    and dashboard, and persist the catalog to `%APPDATA%\\AshUpworkJobHunter\\mcp_tools_cache.json`.
    """
    catalog: list[dict[str, Any]] = []
    categories: dict[str, list[dict[str, Any]]] = {
        "jobs": [],
        "proposals": [],
        "contracts": [],
        "messages": [],
        "attachments": [],
        "accounts": [],
        "dashboard": [],
    }

    for name, tool in sorted(tools_dict.items()):
        nl = name.lower()
        schema = _get_tool_schema(tool)
        props = schema.get("properties", {}) if isinstance(schema, dict) else {}
        action_enum = _extract_action_enum(schema)
        readonly_actions = [a for a in action_enum if is_action_read_only_safe(a)]
        desc = str(getattr(tool, "description", "") or "").strip()
        is_safe = is_tool_name_read_only_safe(name) and (not action_enum or bool(readonly_actions))

        entry = {
            "name": name,
            "description": desc[:260],
            "read_only_safe": is_safe,
            "has_params_wrapper": "params" in props,
            "properties": sorted(props.keys()),
            "all_actions": action_enum,
            "readonly_actions": readonly_actions,
        }
        catalog.append(entry)

        if not is_safe:
            continue

        # Score and map into Phase 1/2 capability buckets
        text_blob = f"{nl} {desc.lower()}"
        if ("find_jobs" in nl) or ("job" in nl and any(k in nl for k in ("find", "search", "list", "get")) and "saved" not in nl):
            categories["jobs"].append(entry)
        if any(k in nl for k in ("proposal", "application", "bid")) or ("proposal" in text_blob and "job" not in nl):
            categories["proposals"].append(entry)
        if any(k in nl for k in ("contract", "offer", "engagement", "assignment")) and "job" not in nl:
            categories["contracts"].append(entry)
        if any(k in nl for k in ("message", "room", "thread", "inbox", "conversation", "chat")):
            categories["messages"].append(entry)
        if any(k in nl for k in ("attach", "file", "document", "asset")) and any(k in text_blob for k in ("attach", "job", "file")):
            categories["attachments"].append(entry)
        if any(k in nl for k in ("list_account", "get_account", "account", "organization", "whoami")):
            categories["accounts"].append(entry)
        if any(k in nl for k in ("dashboard", "connect", "balance")):
            categories["dashboard"].append(entry)

    # Sort each bucket so exact/most-relevant names come first
    def _pick_best(bucket: list[dict[str, Any]], preferred_tokens: tuple[str, ...]) -> list[dict[str, Any]]:
        def _rank(item: dict[str, Any]) -> tuple[int, str]:
            nl = item["name"].lower()
            score = 0
            for idx, tok in enumerate(preferred_tokens):
                if tok in nl:
                    score += (len(preferred_tokens) - idx) * 10
            if any(k in nl for k in ("list", "get", "find", "read", "manage")):
                score += 5
            return (-score, nl)
        return sorted(bucket, key=_rank)

    mapped = {
        "jobs": _pick_best(categories["jobs"], ("find_jobs", "search_jobs", "jobs")),
        "proposals": _pick_best(categories["proposals"], ("proposals", "proposal", "applications")),
        "contracts": _pick_best(categories["contracts"], ("contracts", "contract", "offers", "engagements")),
        "messages": _pick_best(categories["messages"], ("messages", "rooms", "threads", "inbox", "conversations")),
        "attachments": _pick_best(categories["attachments"], ("job_attachments", "attachments", "attachment", "files")),
        "accounts": _pick_best(categories["accounts"], ("list_accounts", "accounts", "organizations")),
        "dashboard": _pick_best(categories["dashboard"], ("freelancer_dashboard", "dashboard", "connects")),
    }

    cache_payload = {
        "updated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_tools": len(catalog),
        "mapped": mapped,
        "summary": {k: [x["name"] for x in v] for k, v in mapped.items()},
        "catalog": catalog,
    }
    try:
        path = get_mcp_tools_cache_path()
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cache_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except Exception:
        pass
    return cache_payload


def _save_last_mcp_raw(kind: str, payload: Any) -> None:
    """Persist the latest raw Upwork MCP search/get JSON for debugging."""
    path = get_last_mcp_raw_path()
    try:
        existing: dict[str, Any] = {}
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8", errors="replace"))
                if isinstance(loaded, dict):
                    existing = loaded
            except Exception:
                existing = {}
        existing[kind] = payload
        existing[f"{kind}_updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except Exception:
        pass


def _strip_untrusted_tags(text: Any) -> str:
    if text is None:
        return ""
    s = str(text)
    s = re.sub(r"</?untrusted_participant_content>", "", s, flags=re.I)
    return s.strip()


def read_last_stderr_lines(max_lines: int = 5) -> list[str]:
    path = get_mcp_stderr_log_path()
    if not path.exists():
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        cleaned = [ln.strip() for ln in lines if ln.strip() and not ln.startswith("--- [")]
        return cleaned[-max_lines:]
    except Exception:
        return []


def _format_exception(exc: BaseException, _seen: Optional[set[int]] = None) -> str:
    """
    Recursively unwrap BaseExceptionGroup / ExceptionGroup (.exceptions) and
    __cause__ / __context__ chains so we surface the real root-cause error message
    instead of generic 'unhandled errors in a TaskGroup'.
    """
    if _seen is None:
        _seen = set()
    if id(exc) in _seen:
        return ""
    _seen.add(id(exc))

    # Unwrap ExceptionGroup / BaseExceptionGroup
    sub_excs = getattr(exc, "exceptions", None)
    if isinstance(sub_excs, tuple) and sub_excs:
        parts = []
        for sub in sub_excs:
            msg = _format_exception(sub, _seen)
            if msg and msg not in parts:
                parts.append(msg)
        if parts:
            return " | ".join(parts)

    # Check chained cause/context for deeper root cause
    base_msg = f"{type(exc).__name__}: {exc}".strip(": ")
    cause = getattr(exc, "__cause__", None)
    if cause is not None and id(cause) not in _seen:
        cause_msg = _format_exception(cause, _seen)
        if cause_msg and cause_msg != base_msg:
            return f"{base_msg} (caused by {cause_msg})"
    context = getattr(exc, "__context__", None)
    if context is not None and not getattr(exc, "__suppress_context__", False) and id(context) not in _seen:
        ctx_msg = _format_exception(context, _seen)
        if ctx_msg and ctx_msg != base_msg and "TaskGroup" in base_msg:
            return ctx_msg
    return base_msg


def _get_tool_schema(tool: Any) -> dict[str, Any]:
    """Compatible with both mcp 2.x (input_schema) and mcp 1.x (inputSchema)."""
    schema = getattr(tool, "input_schema", None)
    if schema is None:
        schema = getattr(tool, "inputSchema", None)
    return schema if isinstance(schema, dict) else {}


def _safe_int(val: Any) -> Optional[int]:
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return int(round(val))
    m = re.search(r"-?\d+", str(val).replace(",", ""))
    return int(m.group(0)) if m else None


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    m = re.search(r"-?\d+(?:\.\d+)?", str(val).replace(",", ""))
    return float(m.group(0)) if m else None


def _first_present(*vals: Any) -> Any:
    for v in vals:
        if v is not None and v != "":
            return v
    return None


def _normalize_role(raw_role: Any, role_label: Any = "", extra_hint: str = "") -> str:
    # Check agency BEFORE freelancer/talent because Upwork uses `FL_AGENCY`
    combined_primary = f"{role_label or ''} {raw_role or ''}".lower()
    if "agency" in combined_primary or "fl_agency" in combined_primary:
        return "agency"
    if any(k in combined_primary for k in ("freelancer", "talent", "contractor")):
        return "freelancer"
    if any(k in combined_primary for k in ("client", "buyer", "employer", "enterprise")):
        return "client"

    hint_low = (extra_hint or "").lower()
    if "agency" in hint_low:
        return "agency"
    if any(k in hint_low for k in ("freelancer", "talent")):
        return "freelancer"
    if "client" in hint_low:
        return "client"

    cleaned = str(role_label or raw_role or "").strip().lower()
    return cleaned or "unknown"


def _role_sort_priority(role: str) -> int:
    r = (role or "").lower()
    if r == "freelancer":
        return 0
    if r == "agency":
        return 1
    if r == "client":
        return 2
    return 3


def extract_accounts_from_payload(payload: Any) -> list[UpworkAccount]:
    """
    Parse Upwork MCP `upwork__list_accounts` (or generic account/org payloads) into
    a deduplicated list of UpworkAccount(org_uid, name, role), sorted with freelancer first.
    """
    found: dict[str, UpworkAccount] = {}

    def _visit(node: Any, parent_key: str = "") -> None:
        if isinstance(node, list):
            for item in node:
                _visit(item, parent_key)
            return

        if isinstance(node, str):
            for m in re.finditer(
                r"(?:org[_\s-]?uid|organization[_\s-]?id|company[_\s-]?id)\s*[:=#]\s*['\"]?(\d{10,25})['\"]?",
                node,
                re.I,
            ):
                uid = m.group(1)
                ctx = node[max(0, m.start() - 120) : min(len(node), m.end() + 120)]
                role = _normalize_role("", "", ctx)
                name_m = re.search(r"(?:name|title|company|account)\s*[:=]\s*([^\n,|;]{2,60})", ctx, re.I)
                name = name_m.group(1).strip(" '\"*") if name_m else f"Upwork Account ({uid[-4:]})"
                if uid not in found:
                    found[uid] = UpworkAccount(org_uid=uid, name=name, role=role)
            return

        if not isinstance(node, dict):
            return

        uid = _first_present(
            node.get("org_uid"),
            node.get("orgUid"),
            node.get("organization_uid"),
            node.get("organizationUid"),
            node.get("organization_id"),
            node.get("organizationId"),
            node.get("company_id"),
            node.get("companyId"),
            node.get("companyReference"),
            node.get("teamUid"),
            node.get("team_uid"),
        )
        if not uid and (
            any(k in parent_key.lower() for k in ("org", "account", "compan", "team", "profile", "member"))
            or any(k in node for k in ("role", "role_label", "accountType", "account_type", "orgType", "companyName", "isFreelancer"))
        ):
            cand_id = _first_present(node.get("uid"), node.get("id"))
            if cand_id and re.fullmatch(r"[A-Za-z0-9_~-]{6,40}", str(cand_id).strip()):
                uid = cand_id

        if uid is not None:
            uid_str = str(uid).strip()
            if uid_str:
                raw_name = _first_present(
                    node.get("name"),
                    node.get("org_name"),
                    node.get("organizationName"),
                    node.get("organization_name"),
                    node.get("companyName"),
                    node.get("company_name"),
                    node.get("displayName"),
                    node.get("display_name"),
                    node.get("title"),
                    node.get("label"),
                    node.get("userName"),
                    node.get("fullName"),
                )
                raw_role = _first_present(
                    node.get("role"),
                    node.get("org_role"),
                    node.get("accountType"),
                    node.get("account_type"),
                    node.get("orgType"),
                    node.get("org_type"),
                    node.get("type"),
                    "freelancer" if node.get("isFreelancer") is True else None,
                    "client" if node.get("isClient") is True else None,
                    "agency" if node.get("isAgency") is True else None,
                )
                role_label = node.get("role_label") or node.get("roleLabel") or ""
                role = _normalize_role(raw_role, role_label, f"{parent_key} {raw_name or ''}")
                name = str(raw_name).strip() if raw_name else f"Upwork {role.title()} ({uid_str[-4:]})"

                existing = found.get(uid_str)
                if not existing or (existing.role == "unknown" and role != "unknown"):
                    found[uid_str] = UpworkAccount(org_uid=uid_str, name=name, role=role)

        for k, v in node.items():
            if isinstance(v, (dict, list, str)):
                _visit(v, str(k))

    _visit(payload)
    accounts = list(found.values())
    accounts.sort(key=lambda a: (_role_sort_priority(a.role), a.name.lower(), a.org_uid))
    return accounts


def _infer_attachment_type(filename: str, mime: str = "") -> str:
    m = (mime or "").lower()
    ext = Path(filename or "").suffix.lower()
    if m.startswith("video/") or ext in (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv"):
        return "video"
    if m.startswith("image/") or ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg", ".psd"):
        return "image"
    if "pdf" in m or "text" in m or "word" in m or "document" in m or ext in (
        ".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".csv", ".xlsx", ".xls", ".pptx", ".ppt", ".srt", ".vtt"
    ):
        return "document"
    if m.startswith("audio/") or ext in (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"):
        return "audio"
    return "file"


def extract_job_attachments(*containers: Any) -> list[dict[str, Any]]:
    """
    Extract client-attached files from Upwork job payloads (`attachments`, `files`,
    `jobAttachments`, `attachedFiles`, `content.attachments`, etc.) into a clean
    deduplicated list of {filename, url, file_type, size_bytes}.
    """
    raw_items: list[Any] = []
    for box in containers:
        if not isinstance(box, dict):
            continue
        for key in ("attachments", "jobAttachments", "job_attachments", "files", "attachedFiles", "attached_files"):
            val = box.get(key)
            if isinstance(val, list):
                raw_items.extend(val)
            elif isinstance(val, dict):
                for subk in ("items", "files", "edges", "nodes", "attachments"):
                    if isinstance(val.get(subk), list):
                        raw_items.extend(val[subk])

    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for entry in raw_items:
        if isinstance(entry, dict) and isinstance(entry.get("node"), dict):
            entry = entry["node"]
        if isinstance(entry, str):
            url = entry.strip()
            if not url:
                continue
            fname = Path(url.split("?")[0]).name or "Attachment"
            key = f"{fname.lower()}|{url}"
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "filename": fname,
                "url": url,
                "file_type": _infer_attachment_type(fname),
                "size_bytes": None,
            })
            continue
        if not isinstance(entry, dict):
            continue

        fname = _strip_untrusted_tags(
            _first_present(
                entry.get("filename"),
                entry.get("fileName"),
                entry.get("file_name"),
                entry.get("name"),
                entry.get("title"),
                entry.get("originalFilename"),
                "",
            )
        )
        url = str(
            _first_present(
                entry.get("url"),
                entry.get("downloadUrl"),
                entry.get("download_url"),
                entry.get("link"),
                entry.get("href"),
                entry.get("uri"),
                entry.get("fileUrl"),
                entry.get("file_url"),
                "",
            )
            or ""
        ).strip()
        if not fname and url:
            fname = Path(url.split("?")[0]).name or "Attachment"
        if not fname and not url:
            continue
        mime = str(_first_present(entry.get("mimeType"), entry.get("mime_type"), entry.get("contentType"), entry.get("file_type"), entry.get("type"), "") or "")
        size_bytes = _safe_int(
            _first_present(
                entry.get("size_bytes"),
                entry.get("sizeBytes"),
                entry.get("fileSize"),
                entry.get("file_size"),
                entry.get("size"),
                entry.get("bytes"),
            )
        )
        dedup_key = f"{fname.lower()}|{url}"
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        out.append({
            "filename": fname or "Attachment",
            "url": url,
            "file_type": _infer_attachment_type(fname, mime),
            "size_bytes": size_bytes,
        })
    return out


def normalize_upwork_job(raw: dict[str, Any], source: str = "mcp") -> dict[str, Any]:
    """
    Deterministically extract all factual fields from official Upwork MCP `find_jobs`
    `action="search"` and `action="get"` payloads (including `data.marketplaceJobPosting`,
    `content`, `contractTerms`, `clientCompanyPublic`, `client_record`, `client_open_jobs`,
    `client_feedback`, `preferred_locations`, `preferred_qualifications`, `questions`, etc.)
    without mutating exact Upwork job IDs or double-prefixing `~02`.
    """
    top = raw if isinstance(raw, dict) else {}

    # Unwrap nested job containers (`data.marketplaceJobPosting`, `job`, `posting`, `result`, `node`)
    posting: dict[str, Any] = {}
    if isinstance(top.get("data"), dict):
        data_obj = top["data"]
        if isinstance(data_obj.get("marketplaceJobPosting"), dict):
            posting = data_obj["marketplaceJobPosting"]
        elif isinstance(data_obj.get("job"), dict):
            posting = data_obj["job"]
        elif isinstance(data_obj.get("posting"), dict):
            posting = data_obj["posting"]
        else:
            posting = data_obj
    else:
        for wrapper in ("marketplaceJobPosting", "job", "job_details", "posting", "result", "node"):
            if isinstance(top.get(wrapper), dict):
                posting = top[wrapper]
                break

    # Primary dict view combining posting + top-level (posting fields take priority where present)
    content_obj = posting.get("content") if isinstance(posting.get("content"), dict) else (
        top.get("content") if isinstance(top.get("content"), dict) else {}
    )
    contract_terms = posting.get("contractTerms") if isinstance(posting.get("contractTerms"), dict) else (
        top.get("contractTerms") if isinstance(top.get("contractTerms"), dict) else {}
    )
    fixed_terms = contract_terms.get("fixedPriceContractTerms") if isinstance(contract_terms.get("fixedPriceContractTerms"), dict) else {}
    hourly_terms = contract_terms.get("hourlyContractTerms") if isinstance(contract_terms.get("hourlyContractTerms"), dict) else {}
    client_pub = posting.get("clientCompanyPublic") if isinstance(posting.get("clientCompanyPublic"), dict) else (
        top.get("clientCompanyPublic") if isinstance(top.get("clientCompanyPublic"), dict) else {}
    )

    raw_url = _first_present(posting.get("url"), top.get("url"), top.get("apply_url"), top.get("link"))
    raw_cipher = _first_present(posting.get("ciphertext"), top.get("ciphertext"))
    raw_id = _first_present(
        posting.get("id"),
        posting.get("job_id"),
        top.get("job_id"),
        top.get("id"),
        top.get("uid"),
        top.get("jobUid"),
        raw_cipher,
        raw_url,
    )
    job_id = exact_job_id(raw_id, url=raw_url, ciphertext=raw_cipher)
    if not job_id:
        job_id = secrets.token_hex(8)

    title = _strip_untrusted_tags(
        _first_present(
            content_obj.get("title"),
            posting.get("title"),
            top.get("title"),
            top.get("subject"),
            "",
        )
    )
    description = _strip_untrusted_tags(
        _first_present(
            content_obj.get("description"),
            posting.get("description"),
            top.get("description"),
            posting.get("description_snippet"),
            top.get("description_snippet"),
            top.get("snippet"),
            top.get("summary"),
            "",
        )
    )

    # Merge client + client_record + clientCompanyPublic
    client: dict[str, Any] = {}
    for ck in ("buyer", "client", "client_record"):
        if isinstance(top.get(ck), dict):
            client.update(top[ck])
        if isinstance(posting.get(ck), dict):
            client.update(posting[ck])
    loc_obj = client.get("location") if isinstance(client.get("location"), dict) else {}
    pub_country = client_pub.get("country")
    pub_country_name = pub_country.get("name") if isinstance(pub_country, dict) else pub_country

    country = str(
        _first_present(
            pub_country_name,
            posting.get("country"),
            top.get("country"),
            top.get("client_country"),
            client.get("country") if not isinstance(client.get("country"), dict) else client["country"].get("name"),
            loc_obj.get("country"),
        )
        or ""
    ).strip()
    state = str(
        _first_present(
            client_pub.get("state"),
            posting.get("state"),
            top.get("state"),
            client.get("state"),
            loc_obj.get("state"),
            loc_obj.get("city"),
        )
        or ""
    ).strip()

    posted_raw = _first_present(
        posting.get("publishedDateTime"),
        posting.get("createdDateTime"),
        top.get("published_date"),
        top.get("created_date"),
        top.get("publishedDateTime"),
        top.get("published_at"),
        top.get("createdDateTime"),
        top.get("createdOn"),
        top.get("posted_at"),
        top.get("posted_time"),
        top.get("dateCreated"),
    )
    if posted_raw:
        posted_at_utc, posted_time_bd = format_bd_time(posted_raw)
    else:
        posted_at_utc, posted_time_bd = "", ""

    amount_obj = (
        fixed_terms.get("amount")
        if isinstance(fixed_terms.get("amount"), dict)
        else (
            posting.get("amount")
            if isinstance(posting.get("amount"), dict)
            else (top.get("amount") if isinstance(top.get("amount"), dict) else {})
        )
    )
    hourly_obj = (
        hourly_terms
        if hourly_terms
        else (
            top.get("hourlyBudget")
            if isinstance(top.get("hourlyBudget"), dict)
            else (top.get("hourly_budget") if isinstance(top.get("hourly_budget"), dict) else {})
        )
    )

    raw_btype = str(
        _first_present(
            contract_terms.get("contractType"),
            posting.get("job_type"),
            top.get("budget_type"),
            top.get("job_type"),
            top.get("jobType"),
            top.get("contractType"),
            top.get("type"),
            "",
        )
    ).lower()

    fixed_amount = _safe_float(
        _first_present(
            amount_obj.get("rawValue"),
            amount_obj.get("amount"),
            amount_obj.get("displayValue"),
            top.get("fixed_amount"),
            top.get("budget_amount"),
            top.get("budget") if ("fix" in raw_btype or isinstance(top.get("budget"), (int, float))) else None,
        )
    )
    hourly_min = _safe_float(
        _first_present(
            hourly_obj.get("hourlyBudgetMin"),
            hourly_obj.get("min"),
            hourly_obj.get("minRate"),
            top.get("hourly_min"),
            top.get("hourlyBudgetMin"),
        )
    )
    hourly_max = _safe_float(
        _first_present(
            hourly_obj.get("hourlyBudgetMax"),
            hourly_obj.get("max"),
            hourly_obj.get("maxRate"),
            top.get("hourly_max"),
            top.get("hourlyBudgetMax"),
        )
    )

    if "hour" in raw_btype or hourly_min is not None or hourly_max is not None:
        budget_type = "hourly"
    elif "fix" in raw_btype or fixed_amount is not None:
        budget_type = "fixed"
    else:
        budget_type = ""

    raw_budget_str = _first_present(
        top.get("budget_text"),
        top.get("hourlyBudgetText"),
        top.get("budget") if isinstance(top.get("budget"), str) else None,
    )
    budget_text = ""
    if budget_type == "hourly":
        if hourly_min is not None and hourly_max is not None:
            budget_text = f"Hourly ${hourly_min:g}-${hourly_max:g}/hr"
        elif hourly_max is not None:
            budget_text = f"Hourly up to ${hourly_max:g}/hr"
        elif hourly_min is not None:
            budget_text = f"Hourly ${hourly_min:g}+/hr"
        elif raw_budget_str:
            budget_text = str(raw_budget_str).strip()
        else:
            budget_text = "Hourly"
    elif budget_type == "fixed" and fixed_amount is not None:
        budget_text = f"Fixed ${fixed_amount:,.0f}"
    elif raw_budget_str:
        budget_text = str(raw_budget_str).strip()

    exp_raw = str(
        _first_present(
            contract_terms.get("experienceLevel"),
            posting.get("experience_level"),
            top.get("experience_level"),
            top.get("experienceLevel"),
            top.get("contractorTier"),
        )
        or ""
    ).strip()
    experience_level = exp_raw.replace("_", " ").title() if exp_raw else ""

    eng_dur = contract_terms.get("engagementDuration")
    eng_dur_label = eng_dur.get("label") if isinstance(eng_dur, dict) else eng_dur
    duration = str(
        _first_present(
            eng_dur_label,
            posting.get("duration"),
            top.get("duration"),
            top.get("durationLabel"),
            top.get("engagementDuration"),
            top.get("engagement"),
        )
        or ""
    ).strip()

    activity_stat = (
        posting.get("activityStat")
        if isinstance(posting.get("activityStat"), dict)
        else (top.get("activityStat") if isinstance(top.get("activityStat"), dict) else {})
    )
    job_activity = (
        activity_stat.get("jobActivity")
        if isinstance(activity_stat.get("jobActivity"), dict)
        else (top.get("job_activity") if isinstance(top.get("job_activity"), dict) else {})
    )

    proposals = str(
        _first_present(
            top.get("proposal_count"),
            top.get("proposals_tier"),
            top.get("proposals"),
            top.get("proposalsTier"),
            top.get("totalApplicants"),
        )
        or ""
    ).strip()
    invites_sent = str(
        _first_present(
            top.get("invites_sent"),
            job_activity.get("invitesSent"),
            job_activity.get("invites_sent"),
            top.get("totalInvitedToInterview"),
        )
        or ""
    ).strip()
    interviewing = str(
        _first_present(
            top.get("interviewing"),
            job_activity.get("totalInvitedToInterview"),
            job_activity.get("invited_to_interview"),
            top.get("totalInterviewed"),
        )
        or ""
    ).strip()
    connects_required = _safe_int(
        _first_present(
            top.get("connects_cost"),
            top.get("connect_price"),
            top.get("connects_required"),
            top.get("connectPrice"),
            top.get("connects"),
            top.get("connect_cost"),
        )
    )

    quals = (
        top.get("preferred_qualifications")
        if isinstance(top.get("preferred_qualifications"), dict)
        else (top.get("qualifications") if isinstance(top.get("qualifications"), dict) else {})
    )
    english_level = str(
        _first_present(
            quals.get("english_proficiency"),
            quals.get("english_level"),
            quals.get("english"),
            quals.get("englishProficiency"),
            top.get("english_level"),
            top.get("englishProficiency"),
            top.get("english_proficiency"),
        )
        or ""
    ).strip()

    # preferred_locations can be a dict (`{"countries": [...], "regions": [...], "location_required": bool}`) OR a list
    pref_loc_block = top.get("preferred_locations")
    if isinstance(pref_loc_block, dict):
        location_required = bool(pref_loc_block.get("location_required"))
        pref_locs_list: list[str] = []
        for lk in ("countries", "regions", "locations"):
            vals = pref_loc_block.get(lk)
            if isinstance(vals, list):
                for x in vals:
                    s = str(x.get("country") or x.get("name") or x) if isinstance(x, dict) else str(x)
                    if s.strip() and s.strip() not in pref_locs_list:
                        pref_locs_list.append(s.strip())
        preferred_locations = pref_locs_list
    else:
        location_required_raw = _first_present(
            top.get("location_required"),
            top.get("locationRequired"),
            quals.get("location_required"),
            quals.get("locationRequired"),
            quals.get("shouldHaveLocation"),
        )
        location_required = bool(location_required_raw) if location_required_raw is not None else False
        pref_locs_raw = _first_present(
            pref_loc_block,
            top.get("preferredLocations"),
            quals.get("locations"),
            quals.get("preferredLocations"),
            quals.get("regions"),
            quals.get("countries"),
            [],
        )
        if isinstance(pref_locs_raw, str):
            preferred_locations = [x.strip() for x in pref_locs_raw.split(",") if x.strip()]
        elif isinstance(pref_locs_raw, list):
            preferred_locations = [
                str(x.get("country") or x.get("name") or x) if isinstance(x, dict) else str(x)
                for x in pref_locs_raw
                if x
            ]
        else:
            preferred_locations = []

    client_hire_rate = _safe_int(
        _first_present(
            top.get("client_hire_rate"),
            top.get("hire_rate"),
            client.get("hire_rate_percent"),
            client.get("hire_rate"),
            client.get("hireRate"),
            client.get("totalHiresRate"),
        )
    )
    client_jobs_posted = _safe_int(
        _first_present(
            top.get("client_jobs_posted"),
            client.get("jobs_posted"),
            client.get("total_posted_jobs"),
            client.get("totalPostedJobs"),
            client.get("postedJobsCount"),
        )
    )
    client_total_hires = _safe_int(
        _first_present(
            top.get("client_total_hires"),
            client.get("jobs_with_hires"),
            client.get("hires"),
            client.get("total_hires"),
            client.get("totalHires"),
            client.get("contracts_total"),
        )
    )
    if client_hire_rate is None and client_jobs_posted and client_jobs_posted > 0 and client_total_hires is not None:
        client_hire_rate = int(round((client_total_hires / client_jobs_posted) * 100))

    spent_raw = _first_present(
        top.get("client_total_spent"),
        top.get("total_spent"),
        client.get("spend_total"),
        client.get("total_spend"),
        client.get("total_spent"),
        client.get("totalSpent"),
    )
    if isinstance(spent_raw, dict):
        spent_val = _safe_float(_first_present(spent_raw.get("amount"), spent_raw.get("rawValue")))
    else:
        spent_val = _safe_float(spent_raw)
    spent_text = f"${spent_val:,.0f}" if spent_val is not None else (str(spent_raw) if spent_raw else "")

    client_rating = _safe_float(
        _first_present(
            top.get("client_rating"),
            client.get("feedback_score"),
            client.get("rating"),
            client.get("totalFeedback"),
            client.get("score"),
        )
    )
    client_review_count = _safe_int(
        _first_present(
            top.get("client_review_count"),
            client.get("feedback_count"),
            client.get("total_reviews"),
            client.get("review_count"),
            client.get("totalReviews"),
            client.get("feedbackCount"),
        )
    )

    # client_open_jobs in `get` is `{"jobs": [...], "shown": N}`; in demo/other payloads it may be a list
    open_jobs_raw = top.get("client_open_jobs")
    if isinstance(open_jobs_raw, dict):
        open_jobs_list = open_jobs_raw.get("jobs") if isinstance(open_jobs_raw.get("jobs"), list) else []
    elif isinstance(open_jobs_raw, list):
        open_jobs_list = open_jobs_raw
    elif isinstance(client.get("open_jobs_list"), list):
        open_jobs_list = client["open_jobs_list"]
    else:
        open_jobs_list = []

    open_job_titles = [
        _strip_untrusted_tags(x.get("title") or x) if isinstance(x, dict) else _strip_untrusted_tags(x)
        for x in open_jobs_list
        if x
    ]
    client_open_jobs = _safe_int(
        _first_present(
            top.get("client_open_jobs_count"),
            client.get("open_jobs"),
            top.get("open_jobs"),
            client.get("openJobsCount"),
            len(open_job_titles) if open_job_titles else None,
        )
    )

    pv_raw = _first_present(
        top.get("client_payment_verified"),
        top.get("payment_verified"),
        client.get("payment_verified"),
        client.get("verification_status"),
        client.get("paymentVerificationStatus"),
        client.get("isPaymentVerified"),
    )
    if isinstance(pv_raw, bool):
        payment_verified: Optional[bool] = pv_raw
    elif isinstance(pv_raw, str):
        low_pv = pv_raw.lower()
        if "unverified" in low_pv or low_pv in ("false", "0", "no"):
            payment_verified = False
        elif "verified" in low_pv or low_pv in ("true", "1", "yes"):
            payment_verified = True
        else:
            payment_verified = None
    else:
        payment_verified = None

    # Screening questions
    sq_raw = _first_present(
        posting.get("questions"),
        posting.get("screeningQuestions"),
        top.get("screening_questions"),
        top.get("questions"),
        top.get("screeningQuestions"),
        [],
    )
    screening_questions: list[str] = []
    if isinstance(sq_raw, list):
        for q in sq_raw:
            if isinstance(q, dict):
                qt = _strip_untrusted_tags(q.get("question") or q.get("text") or "")
                if qt:
                    screening_questions.append(qt)
            elif str(q).strip():
                screening_questions.append(_strip_untrusted_tags(q))

    # Client feedback reviews: `client_feedback` in `get` is `{"reviews": [...]}`
    feedback_block = top.get("client_feedback")
    if isinstance(feedback_block, dict) and isinstance(feedback_block.get("reviews"), list):
        reviews_raw: Any = feedback_block["reviews"]
    else:
        reviews_raw = _first_present(
            feedback_block if isinstance(feedback_block, list) else None,
            top.get("client_reviews"),
            top.get("reviews"),
            client.get("reviews"),
            client.get("feedbacks"),
            [],
        )
    client_reviews_text = ""
    if isinstance(reviews_raw, list):
        lines = []
        for rev in reviews_raw[:15]:
            if isinstance(rev, dict):
                stars = _first_present(rev.get("score"), rev.get("rating"), "")
                comment = _strip_untrusted_tags(_first_present(rev.get("comment"), rev.get("text"), rev.get("feedback"), ""))
                if comment or stars:
                    lines.append(f"[{stars}★] {comment}".strip())
            elif str(rev).strip():
                lines.append(_strip_untrusted_tags(rev))
        client_reviews_text = "\n".join(lines)
    elif isinstance(reviews_raw, str):
        client_reviews_text = _strip_untrusted_tags(reviews_raw)

    client_name = str(_first_present(top.get("client_name"), client.get("name")) or "").strip()

    skills_raw = _first_present(posting.get("skills"), top.get("skills"), [])
    skills: list[str] = []
    if isinstance(skills_raw, list):
        for sk in skills_raw:
            if isinstance(sk, dict):
                n = str(sk.get("prettyName") or sk.get("name") or "").strip()
                if n:
                    skills.append(n)
            elif str(sk).strip():
                skills.append(str(sk).strip())

    attachments = extract_job_attachments(content_obj, posting, top)

    return {
        "job_id": job_id,
        "title": title,
        "apply_url": build_apply_url(job_id),
        "details_url": build_details_url(job_id),
        "posted_at_utc": posted_at_utc,
        "posted_time_bd": posted_time_bd,
        "country": country,
        "state": state,
        "budget_text": budget_text,
        "budget_type": budget_type,
        "fixed_amount": fixed_amount,
        "hourly_min": hourly_min,
        "hourly_max": hourly_max,
        "experience_level": experience_level,
        "duration": duration,
        "proposals": proposals,
        "invites_sent": invites_sent,
        "interviewing": interviewing,
        "connects_required": connects_required,
        "english_level": english_level,
        "location_required": location_required,
        "preferred_locations": preferred_locations,
        "client_name": client_name,
        "client_hire_rate": client_hire_rate,
        "client_jobs_posted": client_jobs_posted,
        "client_total_hires": client_total_hires,
        "client_total_spent": spent_val,
        "client_total_spent_text": spent_text,
        "client_rating": client_rating,
        "client_review_count": client_review_count if client_review_count is not None else 0,
        "client_open_jobs": client_open_jobs if client_open_jobs is not None else 0,
        "client_open_job_titles": open_job_titles,
        "client_payment_verified": payment_verified,
        "client_reviews_text": client_reviews_text,
        "description": description,
        "screening_questions": screening_questions,
        "skills": skills,
        "attachments": attachments,
        "source": source,
        "raw_payload": top,
    }


def merge_job_records(search_job: dict[str, Any], detail_job: dict[str, Any]) -> dict[str, Any]:
    """
    Merge `action="search"` and `action="get"` normalized records so no fields are lost
    when one payload has fields (e.g. `proposals_tier`, `published_date`, `duration` from search)
    and the other has full `description`, `client_record`, `connects_cost`, and `preferred_qualifications`.
    """
    merged = dict(search_job)
    placeholder_strings = {"", "untitled upwork job", "unknown", "not specified", "none"}

    for k, v in detail_job.items():
        if k in ("job_id", "apply_url", "details_url"):
            continue
        if k == "raw_payload":
            merged["raw_payload"] = {
                "search": search_job.get("raw_payload", {}),
                "get": v,
            }
            continue
        if v is None:
            continue
        if isinstance(v, str):
            if v.strip().lower() in placeholder_strings:
                continue
            # Prefer full description from `get` over snippet from `search`
            if k == "description" and len(v.strip()) < len(str(merged.get("description") or "").strip()):
                continue
            merged[k] = v
        elif isinstance(v, list):
            if v:
                merged[k] = v
        elif isinstance(v, bool):
            merged[k] = v
        elif isinstance(v, (int, float)):
            # For counts like client_open_jobs/client_review_count, prefer detail_job if present in client_record
            if k in ("client_open_jobs", "client_review_count") and v == 0 and merged.get(k):
                continue
            merged[k] = v
        else:
            merged[k] = v

    # Preserve exact normalized ID & clean single-~02 URLs
    clean_id = exact_job_id(search_job.get("job_id") or detail_job.get("job_id"))
    merged["job_id"] = clean_id
    merged["apply_url"] = build_apply_url(clean_id)
    merged["details_url"] = build_details_url(clean_id)

    # Apply sensible display defaults only AFTER merging both search & get
    if not str(merged.get("country") or "").strip():
        merged["country"] = "Unknown"
    if not str(merged.get("budget_text") or "").strip():
        merged["budget_text"] = "Not specified"
    if not str(merged.get("proposals") or "").strip():
        merged["proposals"] = "Unknown"
    if not str(merged.get("posted_time_bd") or "").strip():
        utc_iso, bd_str = format_bd_time(None)
        merged["posted_at_utc"] = utc_iso
        merged["posted_time_bd"] = bd_str
    return merged


def _extract_connects_from_payload(obj: Any) -> Optional[int]:
    if isinstance(obj, dict):
        for k in ("connects_balance", "connectsBalance", "available_connects", "availableConnects"):
            if k in obj:
                val = _safe_int(obj[k])
                if val is not None and 0 <= val <= 10000:
                    return val
        for v in obj.values():
            found = _extract_connects_from_payload(v)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj[:10]:
            found = _extract_connects_from_payload(item)
            if found is not None:
                return found
    return None


def clear_mcp_remote_auth_cache() -> list[str]:
    """Delete ~/.mcp-auth (and any legacy token cache) so user can switch Upwork accounts."""
    removed: list[str] = []
    candidates = [Path.home() / ".mcp-auth"]
    for env_key in ("LOCALAPPDATA", "APPDATA"):
        base = os.environ.get(env_key)
        if base:
            candidates.append(Path(base) / "mcp-auth")
            candidates.append(Path(base) / ".mcp-auth")

    for target in candidates:
        if target.exists():
            try:
                if target.is_dir():
                    shutil.rmtree(target, ignore_errors=False)
                else:
                    target.unlink()
                removed.append(str(target))
            except Exception:
                shutil.rmtree(target, ignore_errors=True)
                removed.append(str(target))

    clear_legacy_oauth_tokens()
    return removed


def has_cached_mcp_remote_auth() -> bool:
    auth_dir = Path.home() / ".mcp-auth"
    if not auth_dir.exists() or not auth_dir.is_dir():
        return False
    try:
        return any(auth_dir.rglob("*tokens*.json")) or any(auth_dir.iterdir())
    except Exception:
        return False


class UpworkMcpManager:
    """
    Single-task Queue-based Persistent Upwork MCP Client Manager.

    A dedicated background asyncio worker task enters and exits `stdio_client` /
    `ClientSession` within the SAME task. Every external request (call_tool,
    refresh_accounts, refresh_connects, disconnect) is dispatched through an
    `asyncio.Queue` and resolved via a Future so AnyIO's TaskGroup is never
    crossed between FastAPI route tasks.
    """

    def __init__(self, on_status_change: Optional[Callable[[dict[str, Any]], None]] = None):
        self._status: str = "disconnected"  # disconnected | connecting | connected | error
        self._message: str = ""
        self._error: str = ""
        self._tools: dict[str, Any] = {}
        self._tool_map: dict[str, Any] = load_cached_mcp_tool_map()
        self._worker_task: Optional[asyncio.Task[None]] = None
        self._cmd_queue: Optional[asyncio.Queue[tuple[str, dict[str, Any], asyncio.Future[Any]]]] = None
        self._ready_event: Optional[asyncio.Event] = None
        self._connect_lock = asyncio.Lock()
        self._on_status_change = on_status_change
        cfg = load_config()
        self._connects_balance: Optional[int] = cfg.last_connects_balance

    def get_status(self) -> dict[str, Any]:
        cfg = load_config()
        summary = self._tool_map.get("summary", {}) if isinstance(self._tool_map, dict) else {}
        return {
            "status": self._status,
            "message": self._message,
            "error": self._error,
            "transport": cfg.mcp.transport,
            "server_name": cfg.mcp.server_name,
            "url": cfg.mcp.url,
            "command": cfg.mcp.command,
            "source_path": cfg.mcp.source_path,
            "tools": sorted(self._tools.keys()),
            "tool_capabilities": {
                "jobs": bool(summary.get("jobs")),
                "proposals": bool(summary.get("proposals")),
                "contracts": bool(summary.get("contracts")),
                "messages": bool(summary.get("messages")),
                "attachments": bool(summary.get("attachments")),
                "summary": summary,
                "cache_path": str(get_mcp_tools_cache_path()),
            },
            "has_cached_auth": has_cached_mcp_remote_auth(),
            "connects_balance": self._connects_balance,
            "org_uid": cfg.mcp.org_uid,
            "org_name": cfg.mcp.org_name,
            "org_role": cfg.mcp.org_role,
            "accounts": [a.model_dump() for a in cfg.mcp.accounts],
            "stderr_log_path": str(get_mcp_stderr_log_path()),
        }

    def _emit_status(self) -> None:
        if self._on_status_change:
            try:
                self._on_status_change(self.get_status())
            except Exception:
                pass

    def _set_status(self, status: str, error: str = "", message: str = "") -> None:
        self._status = status
        self._error = error
        self._message = message
        self._emit_status()

    def set_connects_balance(self, balance: Optional[int]) -> None:
        if balance is not None and balance >= 0:
            self._connects_balance = balance
            cfg = load_config()
            cfg.last_connects_balance = balance
            save_config(cfg)
            self._emit_status()

    def select_account(self, org_uid: str) -> dict[str, Any]:
        cfg = load_config()
        target = org_uid.strip()
        if not target:
            raise ValueError("org_uid cannot be empty.")

        matched = next((a for a in cfg.mcp.accounts if a.org_uid == target), None)
        cfg.mcp.org_uid = target
        if matched:
            cfg.mcp.org_name = matched.name
            cfg.mcp.org_role = matched.role
        else:
            cfg.mcp.org_name = cfg.mcp.org_name or f"Account ({target[-4:]})"
            cfg.mcp.org_role = cfg.mcp.org_role or "unknown"
        save_config(cfg)
        self._emit_status()
        return self.get_status()

    # -------------------- Single-Task Worker Lifecycle --------------------

    async def _send_worker_command(
        self, op: str, payload: Optional[dict[str, Any]] = None, timeout: float = TOOL_TIMEOUT_SECONDS
    ) -> Any:
        if not self._worker_task or self._worker_task.done() or self._cmd_queue is None:
            raise RuntimeError(self._error or "Upwork MCP worker is not connected.")
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[Any] = loop.create_future()
        await self._cmd_queue.put((op, payload or {}, fut))
        return await asyncio.wait_for(fut, timeout=timeout)

    async def _stop_worker(self) -> None:
        """Ask the worker task to exit cleanly inside its own task context."""
        task = self._worker_task
        queue = self._cmd_queue
        if task is not None and not task.done():
            if queue is not None:
                try:
                    loop = asyncio.get_running_loop()
                    fut: asyncio.Future[Any] = loop.create_future()
                    await queue.put(("shutdown", {}, fut))
                    await asyncio.wait_for(task, timeout=6.0)
                except Exception:
                    task.cancel()
                    with contextlib.suppress(BaseException):
                        await task
            else:
                task.cancel()
                with contextlib.suppress(BaseException):
                    await task
        self._worker_task = None
        self._cmd_queue = None
        self._ready_event = None
        self._tools = {}

    async def disconnect(self) -> dict[str, Any]:
        async with self._connect_lock:
            await self._stop_worker()
            self._set_status("disconnected", "", "")
            return self.get_status()

    async def sign_out_and_clear_auth(self) -> dict[str, Any]:
        async with self._connect_lock:
            await self._stop_worker()
            removed = clear_mcp_remote_auth_cache()
            cfg = load_config()
            cfg.mcp.org_uid = ""
            cfg.mcp.org_name = ""
            cfg.mcp.org_role = ""
            cfg.mcp.accounts = []
            cfg.last_connects_balance = None
            save_config(cfg)
            self._connects_balance = None
            self._set_status(
                "disconnected",
                "",
                "Signed out and cleared ~/.mcp-auth cache. Click 'Connect Upwork MCP' to sign into any Upwork account.",
            )
            st = self.get_status()
            st["cleared_paths"] = removed
            return st

    def _resolve_stdio_params(self, cfg: McpConfig) -> StdioServerParameters:
        # Refresh PATH dynamically from Windows Registry so newly installed Node.js works without restart
        try:
            from backend.mcp_wizard import refresh_windows_path, resolve_node_binaries
            refresh_windows_path()
        except Exception:
            resolve_node_binaries = None  # type: ignore[assignment]

        env = os.environ.copy()
        env.update(cfg.env or {})

        if cfg.transport == "mcp_remote":
            target_url = (cfg.url or OFFICIAL_UPWORK_MCP_URL).strip()
            cmd, args = default_mcp_remote_command(target_url)
            if resolve_node_binaries is not None:
                bins = resolve_node_binaries()
                if bins.get("npx_path"):
                    cmd = bins["npx_path"]
                    env["PATH"] = os.environ.get("PATH", env.get("PATH", ""))
            return StdioServerParameters(command=cmd, args=args, env=env)

        cmd = cfg.command.strip()
        args = list(cfg.args or [])
        if sys.platform == "win32" and cmd.lower() in ("npx", "npm"):
            resolved = shutil.which(f"{cmd}.cmd") or shutil.which(cmd)
            if resolved:
                cmd = resolved
        return StdioServerParameters(command=cmd, args=args, env=env)

    def _open_stderr_log(self, header: str):
        log_path = get_mcp_stderr_log_path()
        try:
            if log_path.exists() and log_path.stat().st_size > MAX_STDERR_LOG_BYTES:
                # Keep tail of previous log before appending
                tail = "\n".join(read_last_stderr_lines(40))
                log_path.write_text(tail + "\n", encoding="utf-8", errors="replace")
        except Exception:
            pass
        f = open(log_path, "a", encoding="utf-8", errors="replace")
        f.write(f"\n--- [{time.strftime('%Y-%m-%d %H:%M:%S')}] {header} ---\n")
        f.flush()
        return f

    def _build_error_with_stderr(self, exc: BaseException) -> str:
        root_msg = _format_exception(exc)
        tail = read_last_stderr_lines(5)
        if tail:
            return f"{root_msg} | mcp-remote stderr: {' // '.join(tail)}"
        return root_msg

    async def connect(self) -> dict[str, Any]:
        """Start the dedicated MCP worker task and wait up to 180s for OAuth + init."""
        async with self._connect_lock:
            await self._stop_worker()
            cfg = load_config().mcp

            if cfg.transport == "stdio" and not cfg.command.strip():
                self._set_status(
                    "error",
                    "No custom stdio command configured. Reset to Official Upwork Sign-In (mcp-remote) or enter a command.",
                )
                return self.get_status()

            if cfg.transport == "mcp_remote":
                try:
                    from backend.mcp_wizard import resolve_node_binaries
                    npx_path = resolve_node_binaries().get("npx_path") or ""
                except Exception:
                    npx_path = shutil.which("npx.cmd") or shutil.which("npx") or ""
                if not npx_path:
                    self._set_status(
                        "error",
                        "Node.js / npx.cmd was not found on PATH. Open the 1-Click MCP Connector to auto-install Node.js LTS.",
                    )
                    return self.get_status()
                connect_msg = (
                    "Connecting with cached Upwork session..."
                    if has_cached_mcp_remote_auth()
                    else "Launching mcp-remote... Sign in and click Authorize in your browser."
                )
            else:
                connect_msg = f"Connecting to MCP server ({cfg.transport})..."

            self._set_status("connecting", "", connect_msg)
            self._cmd_queue = asyncio.Queue()
            self._ready_event = asyncio.Event()
            self._worker_task = asyncio.create_task(self._worker_main(cfg), name="upwork-mcp-worker")

            timeout_sec = CONNECT_TIMEOUT_SECONDS if cfg.transport == "mcp_remote" else 45.0
            try:
                await asyncio.wait_for(self._ready_event.wait(), timeout=timeout_sec)
            except asyncio.TimeoutError:
                await self._stop_worker()
                tail = read_last_stderr_lines(5)
                extra = f" | mcp-remote stderr: {' // '.join(tail)}" if tail else ""
                self._set_status(
                    "error",
                    f"Timed out after {int(timeout_sec)}s waiting for Upwork sign-in/initialization.{extra}",
                )
                return self.get_status()

            return self.get_status()

    async def _worker_main(self, cfg: McpConfig) -> None:
        """
        Dedicated single-task owner of `stdio_client` / `streamable_http_client` and
        `ClientSession`. Enters and exits all async context managers cleanly in this task.
        """
        errlog_file = None
        try:
            if cfg.transport in ("mcp_remote", "stdio"):
                params = self._resolve_stdio_params(cfg)
                errlog_file = self._open_stderr_log(f"Starting {params.command} {' '.join(params.args)}")
                async with stdio_client(params, errlog=errlog_file) as (read_stream, write_stream):
                    await self._run_session_loop(read_stream, write_stream)
            else:
                headers = dict(cfg.headers or {})
                url = (cfg.url or OFFICIAL_UPWORK_MCP_URL).strip()
                if create_mcp_http_client is not None:
                    http_client = create_mcp_http_client(headers=headers)
                    cm = streamable_http_client(url, http_client=http_client)
                else:
                    cm = streamable_http_client(url, headers=headers)
                async with cm as streams:
                    read_stream, write_stream = streams[0], streams[1]
                    await self._run_session_loop(read_stream, write_stream)
        except asyncio.CancelledError:
            raise
        except BaseException as exc:
            self._tools = {}
            full_err = self._build_error_with_stderr(exc)
            self._set_status("error", f"MCP connection error: {full_err}", "")
            if self._ready_event and not self._ready_event.is_set():
                self._ready_event.set()
            # Fail any pending futures still in the queue
            if self._cmd_queue is not None:
                while not self._cmd_queue.empty():
                    with contextlib.suppress(Exception):
                        _op, _payload, fut = self._cmd_queue.get_nowait()
                        if not fut.done():
                            fut.set_exception(RuntimeError(full_err))
        finally:
            if errlog_file is not None:
                with contextlib.suppress(Exception):
                    errlog_file.flush()
                    errlog_file.close()

    async def _run_session_loop(self, read_stream: Any, write_stream: Any) -> None:
        # 180s read_timeout_seconds ensures browser OAuth handshake never times out initialize()
        async with ClientSession(
            read_stream,
            write_stream,
            read_timeout_seconds=CONNECT_TIMEOUT_SECONDS,
        ) as session:
            await asyncio.wait_for(session.initialize(), timeout=CONNECT_TIMEOUT_SECONDS)
            tools_res = await asyncio.wait_for(session.list_tools(), timeout=30.0)
            self._tools = {t.name: t for t in tools_res.tools}
            self._tool_map = discover_and_cache_mcp_tools(self._tools)

            # Automatically discover available Upwork accounts and connects balance
            await self._discover_accounts_in_worker(session)
            await self._refresh_connects_in_worker(session)

            self._set_status("connected", "", "Connected to Upwork MCP")
            if self._ready_event:
                self._ready_event.set()

            assert self._cmd_queue is not None
            while True:
                op, payload, fut = await self._cmd_queue.get()
                if op == "shutdown":
                    if not fut.done():
                        fut.set_result(True)
                    break
                try:
                    if op == "call_tool":
                        res = await self._invoke_tool_in_worker(
                            session,
                            payload["tool_name"],
                            payload["arguments"],
                        )
                        if not fut.done():
                            fut.set_result(res)
                    elif op == "refresh_accounts":
                        accs = await self._discover_accounts_in_worker(session)
                        if not fut.done():
                            fut.set_result([a.model_dump() for a in accs])
                    elif op == "refresh_connects":
                        bal = await self._refresh_connects_in_worker(session)
                        if not fut.done():
                            fut.set_result(bal)
                    else:
                        if not fut.done():
                            fut.set_exception(ValueError(f"Unknown MCP worker op: {op}"))
                except BaseException as exc:
                    if not fut.done():
                        fut.set_exception(RuntimeError(_format_exception(exc)))

    async def _invoke_tool_in_worker(
        self, session: ClientSession, tool_name: str, arguments: dict[str, Any]
    ) -> Any:
        assert_read_only_tool_call(tool_name, arguments, self._tools.get(tool_name))

        res = await asyncio.wait_for(
            session.call_tool(tool_name, arguments=arguments),
            timeout=TOOL_TIMEOUT_SECONDS,
        )
        parsed_blocks = []
        for block in res.content:
            text = getattr(block, "text", None)
            if not text:
                continue
            try:
                parsed_blocks.append(json.loads(text))
            except Exception:
                parsed_blocks.append({"raw_text": text})
        if len(parsed_blocks) == 1:
            return parsed_blocks[0]
        return parsed_blocks

    # -------------------- Dynamic Account / Organization Discovery --------------------

    def _find_account_discovery_tools(self) -> list[tuple[int, str, dict[str, Any]]]:
        ranked: list[tuple[int, str, dict[str, Any]]] = []
        for name, tool in self._tools.items():
            nl = name.lower()
            if not is_tool_name_read_only_safe(name):
                continue
            schema = _get_tool_schema(tool)
            props = schema.get("properties", {}) if isinstance(schema, dict) else {}
            required = set(schema.get("required") or []) if isinstance(schema, dict) else set()
            if "org_uid" in required or "organization_id" in required:
                continue

            score = 0
            if nl in ("upwork__list_accounts", "list_accounts"):
                score += 50
            elif any(k in nl for k in ("list_accounts", "get_accounts", "organizations", "accounts")):
                score += 20
            elif any(k in nl for k in ("whoami", "user", "profile", "context")):
                score += 5
            if score > 0:
                ranked.append((score, name, props))

        ranked.sort(key=lambda x: (-x[0], x[1]))
        return ranked

    async def _discover_accounts_in_worker(self, session: ClientSession) -> list[UpworkAccount]:
        discovered: dict[str, UpworkAccount] = {}
        candidates = self._find_account_discovery_tools()

        for _score, tool_name, props in candidates[:4]:
            args: dict[str, Any] = {}
            if "action" in props:
                action_schema = props["action"] if isinstance(props["action"], dict) else {}
                enum_vals = action_schema.get("enum") or []
                for preferred in ("list", "get", "accounts", "organizations"):
                    if preferred in enum_vals:
                        args["action"] = preferred
                        break
            try:
                res = await self._invoke_tool_in_worker(session, tool_name, args)
                c = _extract_connects_from_payload(res)
                if c is not None:
                    self._connects_balance = c
                for acc in extract_accounts_from_payload(res):
                    existing = discovered.get(acc.org_uid)
                    if not existing or (existing.role == "unknown" and acc.role != "unknown"):
                        discovered[acc.org_uid] = acc
            except Exception:
                continue
            if discovered:
                break

        accounts = list(discovered.values())
        accounts.sort(key=lambda a: (_role_sort_priority(a.role), a.name.lower(), a.org_uid))

        cfg = load_config()
        if accounts:
            cfg.mcp.accounts = accounts
            existing_match = next((a for a in accounts if a.org_uid == cfg.mcp.org_uid), None)
            chosen = existing_match or accounts[0]  # accounts[0] is first freelancer account
            cfg.mcp.org_uid = chosen.org_uid
            cfg.mcp.org_name = chosen.name
            cfg.mcp.org_role = chosen.role
            if self._connects_balance is not None:
                cfg.last_connects_balance = self._connects_balance
            save_config(cfg)
            self._emit_status()

        return accounts

    async def _refresh_connects_in_worker(self, session: ClientSession) -> Optional[int]:
        cfg = load_config()
        active_org_uid = (cfg.mcp.org_uid or "").strip()
        active_role = (cfg.mcp.org_role or "").lower()

        # Official Upwork MCP freelancer dashboard returns connects_balance cleanly
        if active_org_uid and active_role in ("freelancer", "talent", ""):
            for dash_name in ("upwork__get_freelancer_dashboard", "get_freelancer_dashboard"):
                if dash_name in self._tools:
                    try:
                        res = await self._invoke_tool_in_worker(
                            session,
                            dash_name,
                            {"org_uid": active_org_uid, "action": "check"},
                        )
                        bal = _extract_connects_from_payload(res)
                        if bal is not None:
                            self.set_connects_balance(bal)
                            return bal
                    except Exception:
                        pass

        # Fallback: scan any read-only connects/balance tool
        for name, tool in self._tools.items():
            nl = name.lower()
            if not is_tool_name_read_only_safe(name):
                continue
            if "connect" in nl or "balance" in nl:
                props = _get_tool_schema(tool).get("properties", {})
                args: dict[str, Any] = {}
                if active_org_uid and "org_uid" in props:
                    args["org_uid"] = active_org_uid
                try:
                    res = await self._invoke_tool_in_worker(session, name, args)
                    bal = _extract_connects_from_payload(res)
                    if bal is not None:
                        self.set_connects_balance(bal)
                        return bal
                except Exception:
                    continue
        return self._connects_balance

    # -------------------- Public Async API (Queue-Dispatched) --------------------

    async def ensure_connected(self) -> bool:
        if self._status == "connected" and self._worker_task and not self._worker_task.done():
            return True
        res = await self.connect()
        return res.get("status") == "connected"

    async def _call_tool_safe(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        assert_read_only_tool_call(tool_name, arguments, self._tools.get(tool_name))

        for attempt in range(2):
            ok = await self.ensure_connected()
            if not ok:
                raise RuntimeError(self._error or "Upwork MCP is not connected.")
            try:
                return await self._send_worker_command(
                    "call_tool",
                    {"tool_name": tool_name, "arguments": arguments},
                )
            except Exception as exc:
                if attempt == 0:
                    await self.connect()
                    continue
                raise RuntimeError(f"MCP tool '{tool_name}' failed: {_format_exception(exc)}") from exc
        return None

    async def refresh_accounts(self) -> dict[str, Any]:
        if not await self.ensure_connected():
            raise RuntimeError(self._error or "Upwork MCP is not connected.")
        await self._send_worker_command("refresh_accounts")
        return self.get_status()

    async def refresh_connects_balance(self) -> Optional[int]:
        if self._status != "connected" or not self._worker_task or self._worker_task.done():
            return self._connects_balance
        try:
            return await self._send_worker_command("refresh_connects")
        except Exception:
            return self._connects_balance

    def _get_active_org_uid(self) -> str:
        return (load_config().mcp.org_uid or "").strip()

    def _find_job_tool(self) -> tuple[str, dict[str, Any]]:
        for exact in ("upwork__find_jobs", "upwork_find_jobs", "find_jobs"):
            if exact in self._tools:
                return exact, _get_tool_schema(self._tools[exact])
        for name, tool in self._tools.items():
            nl = name.lower()
            if "job" in nl and ("find" in nl or "search" in nl or "list" in nl) and "saved" not in nl:
                return name, _get_tool_schema(tool)
        raise RuntimeError(
            f"No Upwork job search tool found. Available tools: {sorted(self._tools.keys())}"
        )

    def _extract_job_list(self, payload: Any) -> tuple[list[dict[str, Any]], Optional[str]]:
        next_cursor: Optional[str] = None
        if isinstance(payload, list):
            if len(payload) == 1 and isinstance(payload[0], dict):
                return self._extract_job_list(payload[0])
            return [x for x in payload if isinstance(x, dict)], None

        if isinstance(payload, dict):
            c = _extract_connects_from_payload(payload)
            if c is not None:
                self.set_connects_balance(c)

            page_info = payload.get("pageInfo") if isinstance(payload.get("pageInfo"), dict) else {}
            has_more = payload.get("hasMore")
            if has_more is None and "hasNextPage" in page_info:
                has_more = page_info.get("hasNextPage")

            raw_cursor = _first_present(
                payload.get("next_cursor"),
                payload.get("nextCursor"),
                payload.get("endCursor"),
                page_info.get("endCursor"),
            )
            if raw_cursor and has_more is not False:
                next_cursor = str(raw_cursor)

            for key in ("jobs", "results", "items", "edges", "data", "postings"):
                val = payload.get(key)
                if isinstance(val, list):
                    items = [
                        (x.get("node") if isinstance(x, dict) and isinstance(x.get("node"), dict) else x)
                        for x in val
                        if isinstance(x, dict)
                    ]
                    return items, next_cursor
                if isinstance(val, dict):
                    sub_items, sub_cursor = self._extract_job_list(val)
                    if sub_items:
                        return sub_items, sub_cursor or next_cursor

        return [], None

    async def search_jobs(
        self,
        title: str,
        limit: int = 5,
        offset: int = 0,
        cursor: Optional[str] = None,
    ) -> tuple[list[dict[str, Any]], Optional[str]]:
        """Run `action='search'` sorted by `recency` using the dynamically selected `org_uid`."""
        if not await self.ensure_connected():
            raise RuntimeError(self._error or "Upwork MCP is not connected.")

        tool_name, schema = self._find_job_tool()
        props = schema.get("properties", {}) if isinstance(schema, dict) else {}
        active_org_uid = self._get_active_org_uid()

        # Official Upwork MCP (`upwork__find_jobs`) wraps action filters under `params: {...}`
        uses_params_wrapper = "params" in props
        if uses_params_wrapper:
            params: dict[str, Any] = {
                "title": title,
                "sort": "recency",
                "limit": max(1, min(10, int(limit))),
            }
            if cursor:
                params["cursor"] = cursor
            args: dict[str, Any] = {"action": "search", "params": params}
            if active_org_uid:
                args["org_uid"] = active_org_uid
        else:
            args = {}
            if active_org_uid:
                if "org_uid" in props or "find_jobs" in tool_name:
                    args["org_uid"] = active_org_uid
                elif "organization_id" in props:
                    args["organization_id"] = active_org_uid
            if "action" in props or "find_jobs" in tool_name:
                args["action"] = "search"
            if "title" in props or "find_jobs" in tool_name:
                args["title"] = title
            else:
                for cand in ("query", "q", "search_query", "keyword", "keywords", "searchTerm"):
                    if cand in props:
                        args[cand] = title
                        break
                else:
                    args["title"] = title
            if "sort" in props or "find_jobs" in tool_name:
                args["sort"] = "recency"
            if "limit" in props or "find_jobs" in tool_name:
                args["limit"] = limit
            if cursor and "cursor" in props:
                args["cursor"] = cursor
            elif offset > 0 and "offset" in props:
                args["offset"] = offset

        payload = await self._call_tool_safe(tool_name, args)
        _save_last_mcp_raw("search", payload)
        raw_jobs, next_cursor = self._extract_job_list(payload)
        normalized = [normalize_upwork_job(j, source="mcp") for j in raw_jobs]
        return normalized, next_cursor

    async def get_job_details(self, job_id: str) -> Optional[dict[str, Any]]:
        """Fetch full job details via `action='get'` using the dynamically selected `org_uid`."""
        if not await self.ensure_connected():
            raise RuntimeError(self._error or "Upwork MCP is not connected.")

        exact_id = exact_job_id(job_id)
        tool_name, schema = self._find_job_tool()
        props = schema.get("properties", {}) if isinstance(schema, dict) else {}
        active_org_uid = self._get_active_org_uid()

        if "params" in props:
            args: dict[str, Any] = {
                "action": "get",
                "params": {"id": exact_id},
            }
            if active_org_uid:
                args["org_uid"] = active_org_uid
        else:
            args = {}
            if active_org_uid and ("org_uid" in props or "find_jobs" in tool_name):
                args["org_uid"] = active_org_uid
            if "action" in props or "find_jobs" in tool_name:
                args["action"] = "get"
            for id_key in ("id", "job_id", "jobId", "uid", "ciphertext"):
                if id_key in props:
                    args[id_key] = exact_id
                    break
            else:
                args["id"] = exact_id

        payload = await self._call_tool_safe(tool_name, args)
        _save_last_mcp_raw("get", payload)
        if isinstance(payload, dict):
            c = _extract_connects_from_payload(payload)
            if c is not None:
                self.set_connects_balance(c)
            norm = normalize_upwork_job(payload, source="mcp")
            if not norm.get("attachments"):
                extra_att = await self.fetch_job_attachments(exact_id)
                if extra_att:
                    norm["attachments"] = extra_att
            return norm
        return None

    # -------------------- Phase 2: Read-Only Dynamic Tool Helpers --------------------

    def _get_mapped_tools(self, category: str) -> list[dict[str, Any]]:
        if not self._tool_map or not isinstance(self._tool_map, dict):
            return []
        mapped = self._tool_map.get("mapped") or {}
        entries = mapped.get(category) or []
        return [e for e in entries if e.get("name") in self._tools]

    def _build_dynamic_read_args(
        self,
        tool_name: str,
        preferred_actions: tuple[str, ...],
        params: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        tool = self._tools.get(tool_name)
        schema = _get_tool_schema(tool) if tool else {}
        props = schema.get("properties", {}) if isinstance(schema, dict) else {}
        action_enum = _extract_action_enum(schema)
        readonly_enum = [a for a in action_enum if is_action_read_only_safe(a)]
        active_org_uid = self._get_active_org_uid()

        args: dict[str, Any] = {}
        if active_org_uid:
            if "org_uid" in props:
                args["org_uid"] = active_org_uid
            elif "organization_id" in props:
                args["organization_id"] = active_org_uid

        chosen_action: Optional[str] = None
        if "action" in props:
            for cand in preferred_actions:
                if cand in readonly_enum:
                    chosen_action = cand
                    break
            if not chosen_action and readonly_enum:
                chosen_action = readonly_enum[0]
            elif not chosen_action and not action_enum and preferred_actions:
                chosen_action = preferred_actions[0]
            if chosen_action:
                args["action"] = chosen_action

        clean_params = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
        if "params" in props:
            if clean_params:
                args["params"] = clean_params
        else:
            for k, v in clean_params.items():
                if k in props or not props:
                    args[k] = v
        return args

    def _extract_list_nodes(self, payload: Any, keys: tuple[str, ...]) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            if len(payload) == 1 and isinstance(payload[0], dict):
                nested = self._extract_list_nodes(payload[0], keys)
                if nested:
                    return nested
            return [x for x in payload if isinstance(x, dict)]
        if isinstance(payload, dict):
            for k in keys:
                val = payload.get(k)
                if isinstance(val, list):
                    return [
                        (x.get("node") if isinstance(x, dict) and isinstance(x.get("node"), dict) else x)
                        for x in val
                        if isinstance(x, dict)
                    ]
                if isinstance(val, dict):
                    sub = self._extract_list_nodes(val, keys)
                    if sub:
                        return sub
        return []

    async def fetch_job_attachments(self, job_id: str) -> list[dict[str, Any]]:
        """Read-only fetch of job post attachments if a separate MCP attachment tool exists."""
        if self._status != "connected":
            return []
        entries = self._get_mapped_tools("attachments")
        if not entries:
            return []
        exact_id = exact_job_id(job_id)
        for entry in entries[:2]:
            tool_name = entry["name"]
            args = self._build_dynamic_read_args(
                tool_name,
                preferred_actions=("list", "get", "attachments", "list_attachments"),
                params={"job_id": exact_id, "id": exact_id},
            )
            try:
                payload = await self._call_tool_safe(tool_name, args)
                atts = extract_job_attachments(payload if isinstance(payload, dict) else {"attachments": payload})
                if atts:
                    return atts
            except Exception:
                continue
        return []

    async def list_proposals(self, limit: int = 50) -> tuple[list[dict[str, Any]], str]:
        """
        Read-only sync of submitted proposals from Upwork MCP.
        Returns (normalized_proposals, status_note). Gracefully degrades if unavailable.
        """
        if not await self.ensure_connected():
            return [], "Upwork MCP is not connected."

        entries = self._get_mapped_tools("proposals")
        if not entries:
            return [], "Upwork MCP server did not expose a read-only proposals tool for this account."

        last_err = ""
        for entry in entries[:3]:
            tool_name = entry["name"]
            args = self._build_dynamic_read_args(
                tool_name,
                preferred_actions=("list", "submitted", "active", "search", "get", "proposals"),
                params={"limit": min(50, max(5, int(limit)))},
            )
            try:
                payload = await self._call_tool_safe(tool_name, args)
                _save_last_mcp_raw("proposals", payload)
                raw_nodes = self._extract_list_nodes(
                    payload,
                    ("proposals", "vendorProposals", "applications", "items", "results", "edges", "data"),
                )
                normalized = [normalize_upwork_proposal(n) for n in raw_nodes]
                normalized = [p for p in normalized if p.get("proposal_id")]
                has_view_field = any(p.get("client_viewed") is not None for p in normalized)
                note = ""
                if normalized and not has_view_field:
                    note = "Upwork MCP synced proposals cleanly (note: client view flag is not exposed in this Upwork payload)."
                return normalized, note
            except Exception as exc:
                last_err = str(exc)
                continue

        return [], f"Could not fetch proposals via MCP ({last_err or 'no matching read-only action'})."

    async def list_contracts(self, limit: int = 50) -> tuple[list[dict[str, Any]], str]:
        """
        Read-only sync of active & past hired contracts/offers from Upwork MCP.
        Returns (normalized_contracts, status_note).
        """
        if not await self.ensure_connected():
            return [], "Upwork MCP is not connected."

        entries = self._get_mapped_tools("contracts")
        if not entries:
            return [], "Upwork MCP server did not expose a read-only contracts tool for this account."

        last_err = ""
        for entry in entries[:3]:
            tool_name = entry["name"]
            args = self._build_dynamic_read_args(
                tool_name,
                preferred_actions=("list", "contracts", "active", "history", "search", "get", "offers"),
                params={"limit": min(50, max(5, int(limit)))},
            )
            try:
                payload = await self._call_tool_safe(tool_name, args)
                _save_last_mcp_raw("contracts", payload)
                raw_nodes = self._extract_list_nodes(
                    payload,
                    ("contracts", "offers", "engagements", "assignments", "items", "results", "edges", "data"),
                )
                normalized = [normalize_upwork_contract(n) for n in raw_nodes]
                normalized = [c for c in normalized if c.get("contract_id")]
                return normalized, ""
            except Exception as exc:
                last_err = str(exc)
                continue

        return [], f"Could not fetch contracts via MCP ({last_err or 'no matching read-only action'})."

    async def list_message_rooms(self, limit: int = 30) -> tuple[list[dict[str, Any]], str]:
        """Read-only listing of recent Upwork message rooms/threads."""
        if not await self.ensure_connected():
            return [], "Upwork MCP is not connected."

        entries = self._get_mapped_tools("messages")
        if not entries:
            return [], "Upwork MCP server did not expose a read-only messaging/rooms tool for this account."

        last_err = ""
        for entry in entries[:3]:
            tool_name = entry["name"]
            args = self._build_dynamic_read_args(
                tool_name,
                preferred_actions=("list_rooms", "rooms", "list_threads", "threads", "list", "search"),
                params={"limit": min(40, max(5, int(limit)))},
            )
            try:
                payload = await self._call_tool_safe(tool_name, args)
                _save_last_mcp_raw("message_rooms", payload)
                raw_nodes = self._extract_list_nodes(
                    payload,
                    ("rooms", "threads", "conversations", "channels", "items", "results", "edges", "data"),
                )
                normalized = [normalize_upwork_room(n) for n in raw_nodes]
                normalized = [r for r in normalized if r.get("room_id")]
                return normalized, ""
            except Exception as exc:
                last_err = str(exc)
                continue

        return [], f"Could not list message rooms via MCP ({last_err or 'no matching read-only action'})."

    async def get_room_messages(self, room_id: str, limit: int = 40) -> list[dict[str, Any]]:
        """Read-only fetch of messages inside a single Upwork conversation room."""
        if not room_id or not await self.ensure_connected():
            return []

        entries = self._get_mapped_tools("messages")
        if not entries:
            return []

        active_name = (load_config().mcp.org_name or "").strip().lower()
        for entry in entries[:3]:
            tool_name = entry["name"]
            args = self._build_dynamic_read_args(
                tool_name,
                preferred_actions=("get_messages", "list_messages", "messages", "get", "read", "history"),
                params={"room_id": room_id, "roomId": room_id, "id": room_id, "limit": min(50, max(10, int(limit)))},
            )
            try:
                payload = await self._call_tool_safe(tool_name, args)
                raw_nodes = self._extract_list_nodes(
                    payload,
                    ("messages", "stories", "posts", "items", "results", "edges", "data"),
                )
                if raw_nodes:
                    return [normalize_upwork_message(m, user_name_hint=active_name) for m in raw_nodes]
            except Exception:
                continue
        return []


def _extract_portfolio_urls(text: str) -> str:
    urls = re.findall(r"https?://[^\s<>\"'\)\]]+", text or "")
    cleaned = []
    for u in urls:
        cu = u.rstrip(".,;:")
        if cu and cu not in cleaned:
            cleaned.append(cu)
    return "\n".join(cleaned)


def normalize_upwork_proposal(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize an Upwork MCP proposal payload into our Phase 2 `proposals` schema."""
    node = raw.get("proposal") if isinstance(raw.get("proposal"), dict) else raw
    job_obj = node.get("job") if isinstance(node.get("job"), dict) else (
        node.get("jobPosting") if isinstance(node.get("jobPosting"), dict) else {}
    )
    client_obj = node.get("client") if isinstance(node.get("client"), dict) else (
        job_obj.get("client") if isinstance(job_obj.get("client"), dict) else {}
    )

    prop_id = str(
        _first_present(
            node.get("proposal_id"),
            node.get("proposalId"),
            node.get("id"),
            node.get("uid"),
            node.get("applicationId"),
            "",
        )
        or ""
    ).strip()

    raw_job_id = _first_present(
        node.get("job_id"),
        node.get("jobId"),
        job_obj.get("id"),
        job_obj.get("ciphertext"),
        node.get("jobCiphertext"),
        node.get("jobUrl"),
    )
    job_id = exact_job_id(raw_job_id) if raw_job_id else ""
    if not prop_id and job_id:
        prop_id = f"prop_{job_id}"

    job_title = _strip_untrusted_tags(
        _first_present(
            node.get("job_title"),
            node.get("jobTitle"),
            job_obj.get("title"),
            node.get("title"),
            "Upwork Proposal",
        )
    )

    cover_letter = _strip_untrusted_tags(
        _first_present(
            node.get("cover_letter"),
            node.get("coverLetter"),
            node.get("cover_letter_sent"),
            node.get("message"),
            "",
        )
    )
    portfolio_used = str(
        _first_present(node.get("portfolio_used"), _extract_portfolio_urls(cover_letter), "") or ""
    )

    # Client viewed flag (optional — Upwork may or may not expose it)
    viewed_raw = _first_present(
        node.get("viewed_by_client"),
        node.get("viewedByClient"),
        node.get("client_viewed"),
        node.get("clientViewed"),
        node.get("isViewed"),
        node.get("viewed"),
        node.get("viewedAt"),
        node.get("viewed_at"),
    )
    if isinstance(viewed_raw, bool):
        client_viewed: Optional[bool] = viewed_raw
    elif isinstance(viewed_raw, str) and viewed_raw.strip():
        low_v = viewed_raw.strip().lower()
        if low_v in ("false", "0", "no", "unviewed"):
            client_viewed = False
        else:
            client_viewed = True
    else:
        client_viewed = None

    last_msg = str(
        _first_present(
            node.get("last_message_at"),
            node.get("lastMessageAt"),
            node.get("interviewStartedAt"),
            node.get("interview_at"),
            "",
        )
        or ""
    ).strip()

    raw_status = str(
        _first_present(
            node.get("status"),
            node.get("state"),
            node.get("proposalStatus"),
            node.get("vendorStatus"),
            "",
        )
        or ""
    ).strip().lower()

    if any(k in raw_status for k in ("hired", "accepted", "contract", "offer_accepted")):
        status = "hired"
    elif any(k in raw_status for k in ("declined", "archived", "withdrawn", "rejected", "closed", "expired")):
        status = "declined"
    elif any(k in raw_status for k in ("interview", "message", "replied", "active_chat", "shortlist")) or bool(last_msg):
        status = "message_received"
    elif "view" in raw_status or client_viewed is True:
        status = "viewed"
        client_viewed = True
    else:
        status = "sent"

    client_name = _strip_untrusted_tags(
        _first_present(node.get("client_name"), node.get("clientName"), client_obj.get("name"), client_obj.get("companyName"), "")
    )
    budget_or_rate = str(
        _first_present(
            node.get("budget_or_rate"),
            node.get("chargeRate"),
            node.get("rate"),
            node.get("bidAmount"),
            node.get("amount"),
            "",
        )
        or ""
    ).strip()
    updated_at = str(
        _first_present(
            node.get("updated_at"),
            node.get("updatedAt"),
            node.get("modifiedAt"),
            node.get("createdAt"),
            node.get("submittedAt"),
            time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )
        or ""
    ).strip()

    return {
        "proposal_id": prop_id,
        "job_id": job_id,
        "job_title": job_title,
        "status": status,
        "client_viewed": client_viewed,
        "last_message_at": last_msg,
        "cover_letter_sent": cover_letter,
        "portfolio_used": portfolio_used,
        "client_name": client_name,
        "budget_or_rate": budget_or_rate,
        "source": "mcp",
        "updated_at": updated_at,
        "raw_payload": raw,
    }


def normalize_upwork_contract(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize an Upwork MCP contract/offer payload into our Phase 2 `hired_jobs` schema."""
    node = raw.get("contract") if isinstance(raw.get("contract"), dict) else raw
    job_obj = node.get("job") if isinstance(node.get("job"), dict) else {}
    client_obj = node.get("client") if isinstance(node.get("client"), dict) else (
        node.get("buyer") if isinstance(node.get("buyer"), dict) else {}
    )

    contract_id = str(
        _first_present(
            node.get("contract_id"),
            node.get("contractId"),
            node.get("id"),
            node.get("uid"),
            node.get("offerId"),
            "",
        )
        or ""
    ).strip()

    raw_job_id = _first_present(
        node.get("job_id"),
        node.get("jobId"),
        job_obj.get("id"),
        job_obj.get("ciphertext"),
        node.get("jobCiphertext"),
    )
    job_id = exact_job_id(raw_job_id) if raw_job_id else ""
    job_title = _strip_untrusted_tags(
        _first_present(node.get("title"), node.get("job_title"), node.get("jobTitle"), job_obj.get("title"), "Hired Contract")
    )
    client_name = _strip_untrusted_tags(
        _first_present(node.get("client_name"), node.get("clientName"), client_obj.get("name"), client_obj.get("companyName"), "")
    )
    client_country = str(
        _first_present(node.get("client_country"), client_obj.get("country"), "") or ""
    ).strip()

    rate_raw = _first_present(
        node.get("budget_or_rate"),
        node.get("hourlyRate"),
        node.get("fixedPrice"),
        node.get("amount"),
        node.get("rate"),
        node.get("totalCharge"),
    )
    if isinstance(rate_raw, dict):
        rate_str = str(_first_present(rate_raw.get("displayValue"), rate_raw.get("amount"), rate_raw.get("rawValue"), "") or "")
    else:
        rate_str = str(rate_raw or "").strip()

    hired_at = str(
        _first_present(
            node.get("hired_at"),
            node.get("startDate"),
            node.get("startedAt"),
            node.get("createdAt"),
            node.get("createdDateTime"),
            time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )
        or ""
    ).strip()

    return {
        "contract_id": contract_id,
        "job_id": job_id,
        "job_title": job_title,
        "client_name": client_name,
        "client_country": client_country,
        "budget_or_rate": rate_str,
        "hired_at": hired_at,
        "status": str(_first_present(node.get("status"), node.get("state"), "active") or "active").lower(),
        "source": "mcp",
        "raw_payload": raw,
    }


def normalize_upwork_room(raw: dict[str, Any]) -> dict[str, Any]:
    node = raw.get("room") if isinstance(raw.get("room"), dict) else raw
    room_id = str(_first_present(node.get("room_id"), node.get("roomId"), node.get("id"), node.get("uid"), "") or "").strip()
    job_obj = node.get("job") if isinstance(node.get("job"), dict) else {}
    raw_job_id = _first_present(node.get("job_id"), node.get("jobId"), job_obj.get("id"), node.get("contextJobId"))
    job_id = exact_job_id(raw_job_id) if raw_job_id else ""
    job_title = _strip_untrusted_tags(
        _first_present(node.get("topic"), node.get("job_title"), node.get("jobTitle"), node.get("roomName"), node.get("title"), job_obj.get("title"), "")
    )
    client_name = _strip_untrusted_tags(
        _first_present(node.get("client_name"), node.get("clientName"), node.get("counterpartyName"), node.get("otherPartyName"), "")
    )
    last_msg_at = str(
        _first_present(node.get("last_message_at"), node.get("lastMessageAt"), node.get("recentTimestamp"), node.get("updatedAt"), "") or ""
    ).strip()
    unread = _safe_int(_first_present(node.get("unreadCount"), node.get("unread_count"), 0)) or 0
    return {
        "room_id": room_id,
        "job_id": job_id,
        "job_title": job_title,
        "client_name": client_name,
        "last_message_at": last_msg_at,
        "unread_count": unread,
        "raw_payload": raw,
    }


def normalize_upwork_message(raw: dict[str, Any], user_name_hint: str = "") -> dict[str, Any]:
    node = raw.get("message") if isinstance(raw.get("message"), dict) else raw
    author = node.get("author") if isinstance(node.get("author"), dict) else (
        node.get("sender") if isinstance(node.get("sender"), dict) else {}
    )
    msg_id = str(_first_present(node.get("id"), node.get("messageId"), node.get("storyId"), "") or "").strip()
    sender_name = _strip_untrusted_tags(
        _first_present(node.get("sender_name"), node.get("senderName"), author.get("name"), author.get("displayName"), "")
    )
    sender_role = str(
        _first_present(node.get("sender_role"), node.get("senderRole"), author.get("role"), author.get("type"), "") or ""
    ).strip().lower()
    text = _strip_untrusted_tags(
        _first_present(node.get("text"), node.get("message"), node.get("body"), node.get("content"), "")
    )
    sent_at = str(_first_present(node.get("createdAt"), node.get("sent_at"), node.get("timestamp"), "") or "").strip()

    is_from_user_raw = _first_present(
        node.get("is_from_user"),
        node.get("isOwnMessage"),
        node.get("isFromMe"),
        node.get("isMine"),
        author.get("isMe"),
        author.get("isSelf"),
    )
    if isinstance(is_from_user_raw, bool):
        is_from_user = is_from_user_raw
    elif any(k in sender_role for k in ("freelancer", "talent", "vendor", "contractor", "self", "me")):
        is_from_user = True
    elif any(k in sender_role for k in ("client", "buyer", "employer")):
        is_from_user = False
    elif user_name_hint and sender_name and user_name_hint in sender_name.lower():
        is_from_user = True
    else:
        is_from_user = False

    return {
        "message_id": msg_id,
        "sender_name": sender_name,
        "sender_role": sender_role,
        "is_from_user": is_from_user,
        "text": text,
        "sent_at": sent_at,
    }


def get_sample_demo_jobs() -> list[dict[str, Any]]:
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 600))
    earlier_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 1800))

    raw_samples = [
        {
            "job_id": "2199000000000000001",
            "title": "Long-Term Football Documentary Video Editor (10-12 Min YouTube Storytelling)",
            "publishedDateTime": now_iso,
            "country": "United Kingdom",
            "state": "London",
            "budget_type": "fixed",
            "fixed_amount": 80,
            "budget_text": "Fixed $80 per video",
            "experience_level": "Intermediate",
            "duration": "More than 6 months",
            "proposals": "5 to 10",
            "invites_sent": "1",
            "interviewing": "0",
            "connects_required": 16,
            "english_level": "Conversational",
            "location_required": False,
            "preferred_locations": [],
            "client": {
                "country": "United Kingdom",
                "hire_rate": 82,
                "jobs_posted": 11,
                "total_hires": 9,
                "total_spent": 14500,
                "rating": 4.92,
                "review_count": 8,
                "open_jobs": 1,
                "payment_verified": True,
                "reviews": [
                    {"score": 5.0, "comment": "Oliver is an awesome client with clear scripts and fast feedback."},
                ],
            },
            "description": (
                "We are launching a new football storytelling YouTube channel inspired by Tap-In Football and Maqwell. "
                "We provide locked scripts and clean British voiceover for every 10-12 minute episode.\n\n"
                "We need 3 videos per week with sharp match clip sourcing, clean player graphics, animated scoreboards, and smooth sound design.\n"
                "Include the word STRIKER at the very top of your proposal so I know you read the brief."
            ),
            "screening_questions": [
                "How many football documentaries can you deliver per month?",
                "What is your rate per 10-12 minute video?",
            ],
            "attachments": [
                {
                    "filename": "Channel_Style_Brief_2026.pdf",
                    "url": "https://www.upwork.com/nx/find-work/details/~0221990000000000001",
                    "file_type": "document",
                    "size_bytes": 1842300,
                },
                {
                    "filename": "Scoreboard_Motion_Ref.mp4",
                    "url": "https://www.upwork.com/nx/find-work/details/~0221990000000000001",
                    "file_type": "video",
                    "size_bytes": 14680064,
                },
            ],
        },
        {
            "job_id": "2199000000000000002",
            "title": "YouTube Faceless History & Geopolitics Documentary Editor (Ongoing)",
            "publishedDateTime": earlier_iso,
            "country": "Nigeria",
            "state": "Lagos",
            "budget_type": "fixed",
            "fixed_amount": 120,
            "budget_text": "Fixed $120",
            "experience_level": "Expert",
            "duration": "3 to 6 months",
            "proposals": "10 to 15",
            "invites_sent": "0",
            "interviewing": "0",
            "connects_required": 20,
            "english_level": "Conversational",
            "location_required": False,
            "preferred_locations": ["Europe"],
            "client": {
                "country": "Nigeria",
                "hire_rate": 45,
                "jobs_posted": 11,
                "total_hires": 5,
                "total_spent": 2100,
                "rating": 4.3,
                "review_count": 4,
                "open_jobs": 6,
                "open_jobs_list": [
                    {"title": "YouTube Faceless History Editor"},
                    {"title": "YouTube Faceless History Editor"},
                    {"title": "YouTube Faceless History Editor"},
                ],
                "payment_verified": True,
                "reviews": [
                    {"score": 3.5, "comment": "Client asked for multiple extra revisions beyond scope."},
                ],
            },
            "description": (
                "Looking for a skilled Premiere Pro & After Effects editor for 12-15 min faceless military history and geopolitics videos. "
                "Script and voiceover provided. Looking for archival footage, animated maps, and newspaper overlays. "
                "Please share 2 relevant history documentary samples."
            ),
            "screening_questions": [],
        },
        {
            "job_id": "2199000000000000003",
            "title": "Video Editor Needed for Instagram Reels (Blocked Country Test)",
            "publishedDateTime": now_iso,
            "country": "India",
            "budget_type": "fixed",
            "fixed_amount": 150,
            "budget_text": "Fixed $150",
            "client": {"country": "India", "hire_rate": 80, "total_hires": 5, "total_spent": 5000, "payment_verified": True},
            "description": "Need a Reels editor for our coaching brand.",
        },
        {
            "job_id": "2199000000000000004",
            "title": "Quick YouTube Shorts Editor ($15 Fixed - Low Budget Test)",
            "publishedDateTime": now_iso,
            "country": "United States",
            "budget_type": "fixed",
            "fixed_amount": 15,
            "budget_text": "Fixed $15",
            "client": {"country": "United States", "hire_rate": 90, "total_hires": 10, "total_spent": 8000, "payment_verified": True},
            "description": "Edit 5 shorts for $15 total.",
        },
        {
            "job_id": "2199000000000000005",
            "title": "Senior YouTube Editor - Native English Lock Test",
            "publishedDateTime": now_iso,
            "country": "Canada",
            "budget_type": "hourly",
            "hourly_min": 25,
            "hourly_max": 45,
            "budget_text": "Hourly $25-$45/hr",
            "english_level": "Fluent",
            "client": {"country": "Canada", "hire_rate": 85, "total_hires": 8, "total_spent": 12000, "payment_verified": True},
            "description": "Need a senior editor for weekly talking-head videos.",
        },
    ]
    return [normalize_upwork_job(r, source="demo") for r in raw_samples]
