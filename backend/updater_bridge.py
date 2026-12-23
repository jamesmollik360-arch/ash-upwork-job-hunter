"""
In-app environment checks (Node.js/npx for mcp-remote) and update integration
with GitHub Releases + AppUpdateHelper.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Any, Optional

import httpx

from version import (
    APP_NAME,
    APP_UPDATE_HELPER_MANIFEST_URL,
    APP_VERSION,
    GITHUB_REPO,
)


def _version_tuple(v: str) -> tuple[int, ...]:
    cleaned = (v or "").strip().lstrip("vV")
    nums = re.findall(r"\d+", cleaned)
    return tuple(int(n) for n in nums) if nums else (0, 0, 0)


def is_newer_version(remote_v: str, local_v: str) -> bool:
    return _version_tuple(remote_v) > _version_tuple(local_v)


def _find_in_common_node_dirs(exe_name: str) -> Optional[str]:
    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs" / exe_name,
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "nodejs" / exe_name,
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs" / exe_name,
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def get_node_environment() -> dict[str, Any]:
    """Detect whether Node.js / npx is installed and ready for mcp-remote."""
    npx_path = shutil.which("npx.cmd") or shutil.which("npx") or _find_in_common_node_dirs("npx.cmd")
    node_path = shutil.which("node.exe") or shutil.which("node") or _find_in_common_node_dirs("node.exe")
    winget_path = shutil.which("winget.exe") or shutil.which("winget")
    return {
        "npx_available": bool(npx_path),
        "npx_path": npx_path or "",
        "node_available": bool(node_path),
        "node_path": node_path or "",
        "winget_available": bool(winget_path),
    }


def launch_nodejs_installer() -> dict[str, Any]:
    """
    1-click helper to install Node.js LTS on Windows via winget (in a visible terminal so
    the user sees progress/UAC prompt), falling back to nodejs.org if winget is unavailable.
    """
    winget = shutil.which("winget.exe") or shutil.which("winget")
    if winget and os.name == "nt":
        try:
            cmd = (
                'start "Installing Node.js LTS for Nova Upwork Hunter" cmd /k '
                '"winget install --id OpenJS.NodeJS.LTS -e --accept-package-agreements '
                '--accept-source-agreements && echo. && echo Node.js LTS installed! '
                'Restart Nova Upwork Hunter to connect Upwork MCP."'
            )
            subprocess.Popen(cmd, shell=True)
            return {
                "started": True,
                "method": "winget",
                "message": "Launched Node.js LTS installer via winget. Once it finishes, restart Nova Upwork Hunter.",
            }
        except Exception:
            pass

    download_url = "https://nodejs.org/en/download"
    webbrowser.open(download_url)
    return {
        "started": True,
        "method": "browser",
        "url": download_url,
        "message": "Opened nodejs.org in your browser. Install Node.js LTS and restart Nova Upwork Hunter.",
    }


def find_app_update_helper_exe() -> Optional[Path]:
    """Locate locally installed AppUpdateHelper.exe via Windows Registry or common install paths."""
    if os.name == "nt":
        try:
            import winreg

            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                for subkey in (
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\AppUpdateHelper_is1",
                    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\AppUpdateHelper_is1",
                ):
                    try:
                        with winreg.OpenKey(hive, subkey) as key:
                            loc, _ = winreg.QueryValueEx(key, "InstallLocation")
                            if loc:
                                cand = Path(str(loc).strip().strip('"')) / "AppUpdateHelper.exe"
                                if cand.is_file():
                                    return cand
                    except OSError:
                        continue
        except Exception:
            pass

    common_dirs = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "AppUpdateHelper",
        Path(os.environ.get("LOCALAPPDATA", "")) / "AppUpdateHelper",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "AppUpdateHelper",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "AppUpdateHelper",
    ]
    for d in common_dirs:
        cand = d / "AppUpdateHelper.exe"
        if cand.is_file():
            return cand
    return None


def launch_app_update_helper() -> dict[str, Any]:
    exe = find_app_update_helper_exe()
    if not exe:
        return {
            "launched": False,
            "message": "AppUpdateHelper is not installed on this PC.",
        }
    creation_flags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        if os.name == "nt"
        else 0
    )
    subprocess.Popen([str(exe)], cwd=str(exe.parent), creationflags=creation_flags)
    return {
        "launched": True,
        "path": str(exe),
        "message": "Launched AppUpdateHelper.",
    }


def check_for_app_updates() -> dict[str, Any]:
    """
    Check for updates against BOTH:
      1. AppUpdateHelper's remote manifest.json (`nova_upwork_hunter` entry)
      2. GitHub Releases latest tag (`GITHUB_REPO`)
    Returns structured status comparing latest available version against APP_VERSION.
    """
    helper_exe = find_app_update_helper_exe()
    headers = {"User-Agent": f"{APP_NAME}/{APP_VERSION}"}

    latest_version = APP_VERSION
    download_url = ""
    release_url = f"https://github.com/{GITHUB_REPO}/releases"
    changelog = ""
    source = "none"
    errors: list[str] = []

    with httpx.Client(timeout=10.0, headers=headers, follow_redirects=True) as client:
        # 1. Check AppUpdateHelper manifest.json
        if APP_UPDATE_HELPER_MANIFEST_URL:
            try:
                r = client.get(APP_UPDATE_HELPER_MANIFEST_URL)
                if r.status_code == 200:
                    manifest = r.json()
                    for entry in manifest.get("apps") or []:
                        if isinstance(entry, dict) and entry.get("id") in ("ash_upwork_job_hunter", "nova_upwork_hunter"):
                            v = str(entry.get("latest_version") or "").strip()
                            if v:
                                latest_version = v
                                download_url = str(entry.get("download_url") or "").strip()
                                changelog = str(entry.get("changelog") or "").strip()
                                source = "app_update_helper_manifest"
                            break
            except Exception as exc:
                errors.append(f"Manifest check: {exc}")

        # 2. Check GitHub Releases API
        if GITHUB_REPO and "<" not in GITHUB_REPO:
            try:
                api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
                r = client.get(api_url)
                if r.status_code == 200:
                    rel = r.json()
                    tag = str(rel.get("tag_name") or "").strip().lstrip("vV")
                    if tag and (source == "none" or is_newer_version(tag, latest_version)):
                        latest_version = tag
                        release_url = str(rel.get("html_url") or release_url)
                        changelog = str(rel.get("body") or changelog).strip()
                        source = "github_releases"
                        for asset in rel.get("assets") or []:
                            aname = str(asset.get("name") or "")
                            if (
                                aname.lower().startswith("ashupworkjobhunter_setup")
                                or aname.lower().startswith("novaupworkhunter_setup")
                            ) and aname.lower().endswith(".exe"):
                                download_url = str(asset.get("browser_download_url") or download_url)
                                break
                elif r.status_code == 404 and source == "none":
                    source = "github_no_release_yet"
            except Exception as exc:
                errors.append(f"GitHub check: {exc}")

    update_available = is_newer_version(latest_version, APP_VERSION)
    if update_available:
        message = f"Update available: v{latest_version} (you have v{APP_VERSION})"
    elif source in ("app_update_helper_manifest", "github_releases"):
        message = f"You are up to date (v{APP_VERSION})."
    elif source == "github_no_release_yet":
        message = f"Running v{APP_VERSION}. No newer GitHub release published yet."
    else:
        message = f"Running v{APP_VERSION}. Could not reach update server ({'; '.join(errors) or 'offline'})."

    return {
        "current_version": APP_VERSION,
        "latest_version": latest_version,
        "update_available": update_available,
        "download_url": download_url or release_url,
        "release_url": release_url,
        "changelog": changelog,
        "source": source,
        "app_update_helper_installed": helper_exe is not None,
        "app_update_helper_path": str(helper_exe) if helper_exe else "",
        "message": message,
    }
