r"""
Path resolution & zero-data-loss migration for Ash Upwork Job Hunter.

- Bundled read-only assets (frontend/, assets/, training/) resolve via sys._MEIPASS
  when frozen with PyInstaller (or next to the executable in --onedir builds),
  or from the repository root during development.
- Persistent user state (nova_jobs.db, config.json, mcp_stderr.log, last_mcp_raw.json)
  lives in %APPDATA%\AshUpworkJobHunter\ with automatic one-time migration from
  %APPDATA%\NovaUpworkHunter\ so existing Gemini keys, Upwork MCP settings, and
  seen job IDs are never lost.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_DATA_FOLDER_NAME = "AshUpworkJobHunter"
LEGACY_DATA_FOLDER_NAME = "NovaUpworkHunter"
_MIGRATED = False


def get_bundle_root() -> Path:
    """Return the root directory containing bundled frontend/, assets/, training/."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass).resolve()
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        internal_dir = exe_dir / "_internal"
        if (internal_dir / "frontend").exists():
            return internal_dir
        return exe_dir
    return Path(__file__).resolve().parent.parent


def _migrate_legacy_data_if_needed(target_dir: Path) -> None:
    global _MIGRATED
    if _MIGRATED:
        return
    _MIGRATED = True

    appdata = os.environ.get("APPDATA")
    legacy_dir = (
        Path(appdata) / LEGACY_DATA_FOLDER_NAME
        if appdata
        else Path.home() / f".{LEGACY_DATA_FOLDER_NAME.lower()}"
    )
    if not legacy_dir.is_dir() or legacy_dir.resolve() == target_dir.resolve():
        return

    for fname in ("nova_jobs.db", "config.json", "upwork_oauth_tokens.json"):
        src = legacy_dir / fname
        dst = target_dir / fname
        if src.is_file() and not dst.exists():
            try:
                shutil.copy2(src, dst)
            except Exception:
                pass


def get_user_data_dir() -> Path:
    """Return persistent %APPDATA%\\AshUpworkJobHunter\\ directory, migrating legacy data if needed."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        base = Path(appdata) / APP_DATA_FOLDER_NAME
    else:
        base = Path.home() / f".{APP_DATA_FOLDER_NAME.lower()}"
    base.mkdir(parents=True, exist_ok=True)
    _migrate_legacy_data_if_needed(base)
    return base


def get_frontend_dir() -> Path:
    return get_bundle_root() / "frontend"


def get_assets_dir() -> Path:
    return get_bundle_root() / "assets"


def get_training_dir() -> Path:
    return get_bundle_root() / "training"


def get_db_path() -> Path:
    return get_user_data_dir() / "nova_jobs.db"


def get_config_path() -> Path:
    return get_user_data_dir() / "config.json"


def get_oauth_tokens_path() -> Path:
    return get_user_data_dir() / "upwork_oauth_tokens.json"


def get_sync_state_path() -> Path:
    return get_user_data_dir() / "sync_state.json"


def get_icon_ico_path() -> Path:
    return get_assets_dir() / "icon.ico"


def get_icon_png_path() -> Path:
    p = get_assets_dir() / "app_icon.png"
    return p if p.exists() else get_assets_dir() / "icon.png"


def get_splash_banner_path() -> Path:
    return get_assets_dir() / "splash_banner.webp"


def get_notify_wav_path() -> Path:
    return get_assets_dir() / "upwork_notify.wav"


def get_training_file(filename: str) -> Path:
    """Resolve a bundled training file cleanly with zero hardcoded user paths."""
    bundled = get_training_dir() / filename
    if bundled.exists():
        return bundled
    user_override = get_user_data_dir() / "training" / filename
    if user_override.exists():
        return user_override
    return bundled
