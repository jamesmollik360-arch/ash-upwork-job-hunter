r"""
Persistent configuration management stored in %APPDATA%\NovaUpworkHunter\config.json.
Handles Gemini API key, model selection, Upwork MCP server config (defaulting to
1-click `mcp-remote` against https://mcp.upwork.com/mcp), dynamically selected
Upwork account (`org_uid`), Remote PIN, and app preferences.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import shutil
import sys
import threading
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from backend.paths import get_config_path, get_oauth_tokens_path

OFFICIAL_UPWORK_MCP_URL = "https://mcp.upwork.com/mcp"

DEFAULT_MODELS = [
    {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash (Recommended - Fast & Low Cost)"},
    {"id": "gemini-2.5-flash-lite", "label": "Gemini 2.5 Flash-Lite (Ultra Low Cost)"},
    {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash-Lite"},
    {"id": "gemini-2.5-pro", "label": "Gemini 2.5 Pro (Deepest Reasoning)"},
    {"id": "gemini-2.0-flash", "label": "Gemini 2.0 Flash"},
]


def default_mcp_remote_command(target_url: str = OFFICIAL_UPWORK_MCP_URL) -> tuple[str, list[str]]:
    """
    Resolve npx directly (npx.cmd on Windows via shutil.which or standard nodejs dir)
    without cmd /c wrapping, preventing stdio pipe corruption and orphan processes.
    """
    if sys.platform == "win32":
        import os
        from pathlib import Path

        npx = shutil.which("npx.cmd") or shutil.which("npx")
        if not npx:
            for base in (
                os.environ.get("ProgramFiles", r"C:\Program Files"),
                os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"),
            ):
                cand = Path(base) / "nodejs" / "npx.cmd"
                if cand.is_file():
                    npx = str(cand)
                    break
        npx = npx or "npx.cmd"
    else:
        npx = shutil.which("npx") or "npx"
    return npx, ["-y", "mcp-remote", target_url]


class UpworkAccount(BaseModel):
    org_uid: str
    name: str = ""
    role: str = ""  # freelancer | agency | client | unknown


class McpConfig(BaseModel):
    """
    Upwork MCP connection configuration.
    Supports:
      - transport="mcp_remote": 1-click official Upwork OAuth via
        `cmd /c npx -y mcp-remote https://mcp.upwork.com/mcp` (default)
      - transport="stdio": custom local MCP process (`command`, `args`, `env`)
      - transport="http": custom Streamable HTTP MCP URL + optional headers
    """
    transport: Literal["mcp_remote", "stdio", "http"] = "mcp_remote"
    server_name: str = "upwork-official"
    command: str = ""
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    url: str = OFFICIAL_UPWORK_MCP_URL
    headers: dict[str, str] = Field(default_factory=dict)
    source_path: str = "Official Upwork Sign-In (mcp-remote)"
    org_uid: str = ""
    org_name: str = ""
    org_role: str = ""
    accounts: list[UpworkAccount] = Field(default_factory=list)


class AppConfig(BaseModel):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    mcp: McpConfig = Field(default_factory=McpConfig)
    scan_interval_minutes: int = 10
    scheduler_paused: bool = False
    windows_notifications_enabled: bool = True
    sound_enabled: bool = True
    ntfy_topic: str = ""
    minimize_to_tray: bool = False
    theme: Literal["light", "dark"] = "light"
    remote_pin_enabled: bool = False
    remote_pin_hash: str = ""
    remote_pin_salt: str = ""
    lock_local_window: bool = False
    cloud_sync_enabled: bool = True
    cloud_user_id: str = ""
    cloud_pc_token: str = ""
    cloud_pairing_code: str = ""
    cloud_pairing_expires_at: str = ""
    last_connects_balance: Optional[int] = None


_CONFIG_LOCK = threading.RLock()


def hash_pin(pin: str, salt: Optional[str] = None) -> tuple[str, str]:
    use_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), use_salt.encode("utf-8"), 100_000
    ).hex()
    return digest, use_salt


def verify_pin(pin: str, stored_hash: str, stored_salt: str) -> bool:
    if not stored_hash or not stored_salt:
        return False
    computed, _ = hash_pin(pin, stored_salt)
    return secrets.compare_digest(computed, stored_hash)


def load_config() -> AppConfig:
    with _CONFIG_LOCK:
        path = get_config_path()
        if not path.exists():
            cfg = AppConfig()
            save_config(cfg)
            return cfg
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            # Migrate legacy http_oauth transport -> mcp_remote seamlessly
            mcp_raw = raw.get("mcp")
            migrated = False
            if isinstance(mcp_raw, dict):
                if mcp_raw.get("transport") == "http_oauth":
                    mcp_raw["transport"] = "mcp_remote"
                    mcp_raw["url"] = mcp_raw.get("url") or OFFICIAL_UPWORK_MCP_URL
                    mcp_raw["source_path"] = "Official Upwork Sign-In (mcp-remote)"
                    migrated = True
                # Remove stale hardcoded org_uid if no accounts were ever discovered yet
                if mcp_raw.get("org_uid") == "1951367914931166134" and not mcp_raw.get("accounts"):
                    mcp_raw["org_uid"] = ""
                    mcp_raw["org_name"] = ""
                    mcp_raw["org_role"] = ""
                    migrated = True
            cfg = AppConfig.model_validate(raw)
            if migrated:
                save_config(cfg)
            return cfg
        except Exception:
            cfg = AppConfig()
            save_config(cfg)
            return cfg


def save_config(cfg: AppConfig) -> AppConfig:
    with _CONFIG_LOCK:
        path = get_config_path()
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(cfg.model_dump(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(path)
        return cfg


def clear_legacy_oauth_tokens() -> None:
    path = get_oauth_tokens_path()
    if path.exists():
        try:
            path.unlink()
        except OSError:
            pass
