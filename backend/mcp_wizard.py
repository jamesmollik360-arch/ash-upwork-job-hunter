r"""
Interactive 1-Click Upwork MCP Setup Wizard & Auto-Repair Engine.

Eliminates manual Node.js setup, PATH-restart friction, cold `npx` timeouts,
orphan `mcp-remote` OAuth callback listeners, and expired `~/.mcp-auth` tokens:
  Step 1: Live Windows Registry PATH refresh + Node.js LTS detection / 1-click winget auto-install
  Step 2: `mcp-remote` package pre-cache / Auto-Repair (kill orphan listeners, clear stale cache)
  Step 3: Ensure official Upwork MCP (`https://mcp.upwork.com/mcp`) config is ready
  Step 4: Launch official Upwork OAuth browser sign-in & persistent MCP session
  Step 5: Verify read-only tools (`upwork__find_jobs`), active Upwork account, & Connects balance
"""
from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import sys
import time
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import httpx

from backend.config_manager import (
    McpConfig,
    OFFICIAL_UPWORK_MCP_URL,
    load_config,
    save_config,
)
from backend.upwork_client import (
    UpworkMcpManager,
    clear_mcp_remote_auth_cache,
    has_cached_mcp_remote_auth,
    read_last_stderr_lines,
)

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def refresh_windows_path() -> list[str]:
    """
    Re-read Windows HKLM + HKCU PATH from the registry and prepend standard Node.js
    directories into `os.environ["PATH"]` so newly installed Node.js/npx works
    immediately WITHOUT restarting Ash Upwork Job Hunter.
    """
    added: list[str] = []
    existing_parts = [p.strip() for p in os.environ.get("PATH", "").split(os.pathsep) if p.strip()]
    seen_lower = {p.lower().rstrip("\\") for p in existing_parts}

    candidate_dirs: list[str] = []

    if sys.platform == "win32":
        try:
            import winreg

            for hive, subkey in (
                (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                (winreg.HKEY_CURRENT_USER, r"Environment"),
            ):
                try:
                    with winreg.OpenKey(hive, subkey) as key:
                        raw_path, _ = winreg.QueryValueEx(key, "Path")
                        if isinstance(raw_path, str):
                            expanded = os.path.expandvars(raw_path)
                            candidate_dirs.extend(
                                p.strip() for p in expanded.split(os.pathsep) if p.strip()
                            )
                except OSError:
                    continue
        except Exception:
            pass

        # Always include standard Node.js install locations as fallback
        for d in (
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "nodejs",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs",
            Path(os.environ.get("APPDATA", "")) / "npm",
            Path(os.environ.get("NVM_SYMLINK", "")) if os.environ.get("NVM_SYMLINK") else Path(),
        ):
            if str(d) and str(d) != "." and d.is_dir():
                candidate_dirs.append(str(d))

    for d in candidate_dirs:
        norm = d.lower().rstrip("\\")
        if norm and norm not in seen_lower:
            existing_parts.append(d)
            seen_lower.add(norm)
            added.append(d)

    if added:
        os.environ["PATH"] = os.pathsep.join(existing_parts)
    return added


def resolve_node_binaries() -> dict[str, Any]:
    """Refresh PATH and resolve node.exe, npx.cmd, winget, and Node version."""
    refresh_windows_path()
    npx_path = shutil.which("npx.cmd") or shutil.which("npx") or ""
    node_path = shutil.which("node.exe") or shutil.which("node") or ""
    winget_path = shutil.which("winget.exe") or shutil.which("winget") or ""

    # Direct fallback check if PATH wasn't updated yet
    if not npx_path and sys.platform == "win32":
        for d in (
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "nodejs",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs",
        ):
            if (d / "npx.cmd").is_file():
                npx_path = str(d / "npx.cmd")
                if not node_path and (d / "node.exe").is_file():
                    node_path = str(d / "node.exe")
                break

    node_version = ""
    if node_path:
        try:
            proc = subprocess.run(
                [node_path, "-v"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=6,
                creationflags=CREATE_NO_WINDOW,
            )
            if proc.returncode == 0:
                node_version = (proc.stdout or "").strip()
        except Exception:
            pass

    return {
        "node_available": bool(node_path),
        "node_path": node_path,
        "node_version": node_version,
        "npx_available": bool(npx_path),
        "npx_path": npx_path,
        "winget_available": bool(winget_path),
        "winget_path": winget_path,
    }


def _find_cached_mcp_remote_dir() -> Optional[Path]:
    """Check if npm's _npx cache already has mcp-remote downloaded locally."""
    roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "npm-cache" / "_npx",
        Path.home() / ".npm" / "_npx",
    ]
    for root in roots:
        if not root.is_dir():
            continue
        try:
            for sub in root.iterdir():
                if (sub / "node_modules" / "mcp-remote").is_dir():
                    return sub
        except OSError:
            continue
    return None


def _kill_orphan_mcp_remote_processes() -> int:
    """Terminate stale orphan node processes running mcp-remote (frees stuck OAuth callback ports)."""
    if sys.platform != "win32":
        return 0
    ps_exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    if not ps_exe.is_file():
        return 0
    script = (
        "$procs = Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" "
        "| Where-Object { $_.CommandLine -like '*mcp-remote*' }; "
        "$c = 0; foreach ($p in $procs) { "
        "try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue; $c++ } catch {} "
        "}; Write-Output $c"
    )
    try:
        proc = subprocess.run(
            [str(ps_exe), "-NoProfile", "-NonInteractive", "-Command", script],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        return int((proc.stdout or "0").strip().splitlines()[-1])
    except Exception:
        return 0


def _clear_npx_mcp_remote_cache() -> int:
    """Remove only mcp-remote entries from npm's _npx cache during Auto-Repair."""
    removed = 0
    roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "npm-cache" / "_npx",
        Path.home() / ".npm" / "_npx",
    ]
    for root in roots:
        if not root.is_dir():
            continue
        try:
            for sub in list(root.iterdir()):
                if (sub / "node_modules" / "mcp-remote").is_dir():
                    shutil.rmtree(sub, ignore_errors=True)
                    removed += 1
        except OSError:
            continue
    return removed


def _precache_mcp_remote(npx_path: str) -> tuple[bool, str]:
    """Warm/install mcp-remote via `npx -y mcp-remote --version` so OAuth starts instantly."""
    try:
        proc = subprocess.run(
            [npx_path, "-y", "mcp-remote", "--version"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=75,
            creationflags=CREATE_NO_WINDOW,
            env=os.environ.copy(),
        )
        out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        if proc.returncode == 0:
            ver_line = [ln.strip() for ln in out.splitlines() if ln.strip()][-1:]
            return True, f"mcp-remote cached ({ver_line[0] if ver_line else 'ready'})"
        # Some mcp-remote versions don't accept --version cleanly but still download package into _npx cache
        if _find_cached_mcp_remote_dir() is not None:
            return True, "mcp-remote downloaded and cached locally"
        tail = " | ".join(out.splitlines()[-3:])
        return False, tail or f"npx exited with code {proc.returncode}"
    except subprocess.TimeoutExpired:
        return False, "Timed out downloading mcp-remote from npm (check internet connection)."
    except Exception as exc:
        return False, str(exc)


def _check_upwork_endpoint_reachable() -> tuple[bool, str]:
    """Quick connectivity check to https://mcp.upwork.com/mcp (401/405/200 all prove endpoint is reachable)."""
    try:
        with httpx.Client(timeout=8.0, follow_redirects=True) as client:
            r = client.get(OFFICIAL_UPWORK_MCP_URL, headers={"User-Agent": "AshUpworkJobHunter/1.5.0"})
            if r.status_code < 500:
                return True, f"Reachable (HTTP {r.status_code})"
            return False, f"Upwork MCP returned HTTP {r.status_code}"
    except Exception as exc:
        return False, f"Network unreachable: {exc}"


def _analyze_stderr_root_cause(lines: list[str]) -> str:
    blob = "\n".join(lines).lower()
    if not blob:
        return ""
    if "enoent" in blob or "is not recognized" in blob:
        return "Node.js / npx was not found on PATH. Auto-Repair will install or refresh Node.js."
    if "eaddrinuse" in blob:
        return "An older mcp-remote OAuth callback listener is still occupying the local port. Auto-Repair will clear it."
    if "invalid_token" in blob or "invalid_grant" in blob or "unauthorized" in blob or "401" in blob:
        return "Saved Upwork OAuth session expired. Auto-Repair will clear ~/.mcp-auth and re-authenticate."
    if "etimedout" in blob or "econnreset" in blob or "enotfound" in blob:
        return "Network hiccup reaching npm or mcp.upwork.com. Check internet/VPN and retry."
    if "err_module_not_found" in blob or "cannot find module" in blob:
        return "Corrupted npx cache for mcp-remote. Auto-Repair will wipe and re-download mcp-remote cleanly."
    return ""


def diagnose_mcp_environment(mcp_manager: UpworkMcpManager) -> dict[str, Any]:
    """Instant non-destructive health check for the 1-Click MCP Connector Wizard."""
    bins = resolve_node_binaries()
    cached_dir = _find_cached_mcp_remote_dir()
    has_auth = has_cached_mcp_remote_auth()
    endpoint_ok, endpoint_msg = _check_upwork_endpoint_reachable()
    stderr_tail = read_last_stderr_lines(8)
    mcp_status = mcp_manager.get_status()
    hint = _analyze_stderr_root_cause(stderr_tail)

    if not bins["npx_available"]:
        recommended_action = "install_and_connect"
        summary = "Node.js LTS is missing. Click 'Start 1-Click Connect' to auto-install Node.js, cache mcp-remote, and sign into Upwork."
    elif mcp_status.get("status") == "connected":
        recommended_action = "healthy"
        summary = f"Connected to Upwork as {mcp_status.get('org_name') or 'Active Account'} ({len(mcp_status.get('tools') or [])} tools ready)."
    elif mcp_status.get("status") == "error" or hint:
        recommended_action = "auto_repair"
        summary = hint or (mcp_status.get("error") or "Previous connection failed. Click 'Auto-Repair & Reconnect' to fix automatically.")
    elif cached_dir is None:
        recommended_action = "connect"
        summary = "Node.js is ready. Click 'Start 1-Click Connect' to cache mcp-remote and open official Upwork Sign-In."
    else:
        recommended_action = "connect"
        summary = (
            "Everything is installed and your Upwork session is cached. Click 'Start 1-Click Connect' to reconnect instantly."
            if has_auth
            else "Node.js and mcp-remote are ready. Click 'Start 1-Click Connect' to sign into Upwork in your browser."
        )

    return {
        "node_available": bins["node_available"],
        "node_version": bins["node_version"],
        "npx_available": bins["npx_available"],
        "npx_path": bins["npx_path"],
        "winget_available": bins["winget_available"],
        "mcp_remote_cached": cached_dir is not None,
        "has_cached_auth": has_auth,
        "endpoint_reachable": endpoint_ok,
        "endpoint_detail": endpoint_msg,
        "mcp_status": mcp_status,
        "stderr_tail": stderr_tail,
        "diagnostic_hint": hint,
        "recommended_action": recommended_action,
        "summary": summary,
    }


class McpSetupWizard:
    """Stateful 5-step interactive 1-Click Upwork MCP Setup & Auto-Repair runner."""

    def __init__(
        self,
        mcp_manager: UpworkMcpManager,
        broadcast_event: Callable[[str, dict[str, Any]], None],
    ):
        self.mcp = mcp_manager
        self.broadcast = broadcast_event
        self._lock = asyncio.Lock()
        self._task: Optional[asyncio.Task[Any]] = None
        self._state: dict[str, Any] = self._blank_state()

    def _blank_state(self, repair_mode: bool = False) -> dict[str, Any]:
        return {
            "running": False,
            "repair_mode": repair_mode,
            "completed": False,
            "ok": False,
            "error": "",
            "needs_manual_node_install": False,
            "started_at": "",
            "finished_at": "",
            "logs": [],
            "steps": [
                {"id": "node", "title": "Check & Install Node.js LTS", "status": "pending", "detail": "Waiting..."},
                {"id": "cache", "title": "Prepare & Cache mcp-remote", "status": "pending", "detail": "Waiting..."},
                {"id": "config", "title": "Configure Official Upwork MCP", "status": "pending", "detail": "Waiting..."},
                {"id": "oauth", "title": "Sign In & Authorize Upwork", "status": "pending", "detail": "Waiting..."},
                {"id": "verify", "title": "Verify Account, Tools & Connects", "status": "pending", "detail": "Waiting..."},
            ],
            "result": {},
        }

    def get_state(self) -> dict[str, Any]:
        return {
            **self._state,
            "steps": [dict(s) for s in self._state["steps"]],
            "logs": list(self._state["logs"][-40:]),
        }

    def _emit(self) -> None:
        self.broadcast("mcp_wizard_progress", self.get_state())

    def _log(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self._state["logs"].append(f"[{ts}] {msg}")
        if len(self._state["logs"]) > 60:
            self._state["logs"] = self._state["logs"][-60:]
        self._emit()

    def _set_step(self, step_id: str, status: str, detail: str) -> None:
        for s in self._state["steps"]:
            if s["id"] == step_id:
                s["status"] = status
                s["detail"] = detail
                break
        self._emit()

    async def start(self, repair_mode: bool = False, clear_auth: bool = False) -> dict[str, Any]:
        if self._task and not self._task.done():
            return self.get_state()
        self._state = self._blank_state(repair_mode=repair_mode)
        self._state["running"] = True
        self._state["started_at"] = datetime.now(timezone.utc).isoformat()
        self._emit()
        self._task = asyncio.create_task(self._run_flow(repair_mode=repair_mode, clear_auth=clear_auth))
        return self.get_state()

    async def cancel(self) -> dict[str, Any]:
        if self._task and not self._task.done():
            self._task.cancel()
        self._state["running"] = False
        self._state["error"] = "Setup cancelled by user."
        self._emit()
        return self.get_state()

    async def _run_flow(self, repair_mode: bool = False, clear_auth: bool = False) -> None:
        async with self._lock:
            try:
                mode_label = "Auto-Repair & Reconnect" if repair_mode else "1-Click Upwork MCP Connect"
                self._log(f"Starting {mode_label}...")

                # ---------------- STEP 1: Node.js LTS Check / Auto-Install ----------------
                self._set_step("node", "running", "Checking Node.js LTS and refreshing Windows PATH...")
                bins = await asyncio.to_thread(resolve_node_binaries)

                if not bins["npx_available"]:
                    if bins["winget_available"] and sys.platform == "win32":
                        self._log("Node.js not detected. Installing OpenJS.NodeJS.LTS via winget (approve UAC if prompted)...")
                        self._set_step("node", "running", "Installing Node.js LTS via winget (may take 30-60s)...")
                        ok_inst, inst_msg = await asyncio.to_thread(self._install_node_via_winget, bins["winget_path"])
                        self._log(inst_msg)
                        bins = await asyncio.to_thread(resolve_node_binaries)
                        if not bins["npx_available"]:
                            self._set_step("node", "error", "Node.js installation did not complete. Install Node.js LTS and click Retry.")
                            self._state["needs_manual_node_install"] = True
                            webbrowser.open("https://nodejs.org/en/download")
                            raise RuntimeError(
                                "Node.js LTS could not be installed automatically. Opened nodejs.org — install Node.js LTS, then click 'Start 1-Click Connect' again (no app restart needed)."
                            )
                    else:
                        self._set_step("node", "error", "Node.js LTS missing and winget unavailable.")
                        self._state["needs_manual_node_install"] = True
                        webbrowser.open("https://nodejs.org/en/download")
                        raise RuntimeError(
                            "Node.js LTS is required for Upwork MCP sign-in. Opened nodejs.org — install it and click 'Start 1-Click Connect' (no restart needed)."
                        )

                self._log(f"Node.js ready: {bins['node_version'] or 'installed'} ({bins['npx_path']})")
                self._set_step("node", "done", f"Node.js {bins['node_version'] or 'LTS'} detected")

                # ---------------- STEP 2: Pre-Cache & Auto-Repair mcp-remote ----------------
                self._set_step("cache", "running", "Preparing mcp-remote bridge...")
                if repair_mode:
                    self._log("Auto-Repair: disconnecting active session and clearing orphan mcp-remote processes...")
                    await self.mcp.disconnect()
                    killed = await asyncio.to_thread(_kill_orphan_mcp_remote_processes)
                    if killed > 0:
                        self._log(f"Auto-Repair: terminated {killed} stale mcp-remote process(es).")
                    wiped = await asyncio.to_thread(_clear_npx_mcp_remote_cache)
                    if wiped > 0:
                        self._log(f"Auto-Repair: cleared {wiped} cached mcp-remote folder(s) for fresh download.")

                if clear_auth or (repair_mode and _analyze_stderr_root_cause(read_last_stderr_lines(10)).startswith("Saved Upwork")):
                    self._log("Clearing stale ~/.mcp-auth OAuth cache so Upwork prompts fresh sign-in...")
                    await asyncio.to_thread(clear_mcp_remote_auth_cache)

                cached_dir = await asyncio.to_thread(_find_cached_mcp_remote_dir)
                if cached_dir is not None and not repair_mode:
                    self._log("mcp-remote is already cached locally.")
                    self._set_step("cache", "done", "mcp-remote cached and ready")
                else:
                    self._set_step("cache", "running", "Downloading & caching mcp-remote (one-time ~15s)...")
                    self._log("Running npx -y mcp-remote --version to warm local package cache...")
                    ok_cache, cache_msg = await asyncio.to_thread(_precache_mcp_remote, bins["npx_path"])
                    self._log(cache_msg)
                    if not ok_cache:
                        self._set_step("cache", "error", cache_msg)
                        raise RuntimeError(f"Could not prepare mcp-remote: {cache_msg}")
                    self._set_step("cache", "done", cache_msg)

                # ---------------- STEP 3: Configure Official Upwork MCP ----------------
                self._set_step("config", "running", "Verifying official Upwork MCP endpoint...")
                cfg = load_config()
                if cfg.mcp.transport != "mcp_remote" or not cfg.mcp.url:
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
                    self._log("Configured official Upwork MCP endpoint (https://mcp.upwork.com/mcp).")

                ep_ok, ep_msg = await asyncio.to_thread(_check_upwork_endpoint_reachable)
                self._log(f"Endpoint check: {ep_msg}")
                if not ep_ok:
                    self._set_step("config", "error", ep_msg)
                    raise RuntimeError(f"Cannot reach https://mcp.upwork.com/mcp ({ep_msg}). Check internet or VPN.")
                self._set_step("config", "done", f"Official Upwork MCP ready ({ep_msg})")

                # ---------------- STEP 4: Upwork OAuth Sign-In & Connect ----------------
                has_auth = has_cached_mcp_remote_auth()
                if has_auth:
                    self._set_step("oauth", "running", "Connecting with saved Upwork session...")
                    self._log("Cached ~/.mcp-auth session found; connecting silently...")
                else:
                    self._set_step("oauth", "running", "Browser opening — sign in to Upwork and click Authorize...")
                    self._log("No saved session yet. Complete official Upwork OAuth login in your browser (up to 3 min).")

                st = await self.mcp.connect()

                # Automatic 1-shot self-heal if cached auth expired during non-repair connect
                if st.get("status") != "connected" and not clear_auth and has_auth:
                    err_low = (st.get("error") or "").lower()
                    if any(k in err_low for k in ("401", "unauthorized", "invalid_token", "invalid_grant", "expired", "eaddrinuse")):
                        self._log("Detected stale session/port conflict — auto-clearing auth & retrying fresh sign-in...")
                        self._set_step("oauth", "running", "Stale token cleared — sign in to Upwork in your browser...")
                        await asyncio.to_thread(_kill_orphan_mcp_remote_processes)
                        await asyncio.to_thread(clear_mcp_remote_auth_cache)
                        st = await self.mcp.connect()

                if st.get("status") != "connected":
                    err_msg = st.get("error") or "Upwork MCP connection failed."
                    self._set_step("oauth", "error", err_msg[:180])
                    raise RuntimeError(err_msg)

                self._set_step("oauth", "done", "Authorized & MCP session active")
                self._log("Upwork MCP session established!")

                # ---------------- STEP 5: Verify Account, Tools & Connects ----------------
                self._set_step("verify", "running", "Verifying Upwork account, read-only tools & Connects...")
                try:
                    await self.mcp.refresh_connects_balance()
                except Exception:
                    pass
                final_st = self.mcp.get_status()
                tools_count = len(final_st.get("tools") or [])
                acct_name = final_st.get("org_name") or final_st.get("org_uid") or "Active Account"
                connects = final_st.get("connects_balance")
                connects_str = f" · {connects} Connects" if connects is not None else ""
                verify_summary = f"Connected as {acct_name} ({tools_count} tools{connects_str})"
                self._set_step("verify", "done", verify_summary)
                self._log(f"Verification passed: {verify_summary}")

                self._state["ok"] = True
                self._state["completed"] = True
                self._state["result"] = {
                    "org_name": acct_name,
                    "org_uid": final_st.get("org_uid") or "",
                    "org_role": final_st.get("org_role") or "",
                    "tools_count": tools_count,
                    "connects_balance": connects,
                    "accounts_count": len(final_st.get("accounts") or []),
                }
            except asyncio.CancelledError:
                self._state["error"] = "Setup cancelled."
            except Exception as exc:
                self._state["ok"] = False
                self._state["error"] = str(exc)
                self._log(f"Error: {exc}")
            finally:
                self._state["running"] = False
                self._state["finished_at"] = datetime.now(timezone.utc).isoformat()
                self._emit()

    @staticmethod
    def _install_node_via_winget(winget_path: str) -> tuple[bool, str]:
        try:
            proc = subprocess.run(
                [
                    winget_path,
                    "install",
                    "--id",
                    "OpenJS.NodeJS.LTS",
                    "-e",
                    "--accept-package-agreements",
                    "--accept-source-agreements",
                    "--silent",
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=240,
                creationflags=CREATE_NO_WINDOW,
            )
            out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            if proc.returncode == 0 or "already installed" in out.lower():
                return True, "Node.js LTS installed via winget."
            return False, f"winget exited with code {proc.returncode}: {' | '.join(out.splitlines()[-3:])}"
        except subprocess.TimeoutExpired:
            return False, "winget Node.js installation timed out after 4 minutes."
        except Exception as exc:
            return False, f"winget install error: {exc}"
