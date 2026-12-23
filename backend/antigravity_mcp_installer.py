"""1-Click Antigravity (and Multi-Agent) MCP Connector Installer & Stdio Self-Test
for Ash Upwork Job Hunter.

Safely registers `ash-upwork-job-hunter` into:
  - Google Antigravity (Primary): ~/.gemini/config/mcp_config.json
    (and syncs legacy ~/.gemini/antigravity/mcp_config.json if present)
  - Claude Desktop (Optional): %APPDATA%/Claude/claude_desktop_config.json
  - Claude Code (Optional): ~/.claude.json
  - Cursor (Optional): ~/.cursor/mcp.json

All writes create a `.bak` backup, write atomically via `.tmp`, and preserve every other
MCP server entry untouched.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVER_KEY = "ash-upwork-job-hunter"
EXPECTED_TOOL_COUNT = 18


def get_primary_antigravity_config_path() -> Path:
    return Path.home() / ".gemini" / "config" / "mcp_config.json"


def get_legacy_antigravity_config_path() -> Path:
    return Path.home() / ".gemini" / "antigravity" / "mcp_config.json"


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _agent_definitions() -> List[Tuple[str, str, Path]]:
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    appdata = Path(os.environ.get("APPDATA") or (home / "AppData" / "Roaming"))
    return [
        ("antigravity", "Google Antigravity", home / ".gemini" / "config" / "mcp_config.json"),
        ("claude_desktop", "Claude Desktop", appdata / "Claude" / "claude_desktop_config.json"),
        ("claude_code", "Claude Code", home / ".claude.json"),
        ("cursor", "Cursor", home / ".cursor" / "mcp.json"),
    ]


def build_mcp_server_entry(
    executable: Optional[str] = None,
    frozen: Optional[bool] = None,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Build the exact `mcpServers['ash-upwork-job-hunter']` entry for frozen EXE or Python dev mode."""
    is_frozen = getattr(sys, "frozen", False) if frozen is None else bool(frozen)
    exe_path = str(Path(executable or sys.executable).resolve())
    if is_frozen:
        return {
            "command": exe_path,
            "args": ["--mcp"],
            "timeoutSeconds": 600,
            "disabled": False,
        }
    root = str((project_root or get_project_root()).resolve())
    return {
        "command": exe_path,
        "args": ["-m", "backend.mcp_server"],
        "env": {"PYTHONPATH": root},
        "timeoutSeconds": 600,
        "disabled": False,
    }


def _read_json_safe(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _atomic_write_json_with_backup(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        bak = path.with_suffix(path.suffix + ".bak")
        try:
            shutil.copy2(path, bak)
        except Exception:
            pass
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _resolve_agent_targets(agent_id: str, config_path: Optional[Path] = None, sync_legacy: bool = True) -> Tuple[str, Path, List[Path]]:
    if config_path is not None:
        p = Path(config_path)
        return ("Google Antigravity", p, [p])

    aid = (agent_id or "antigravity").strip().lower()
    for tid, name, path in _agent_definitions():
        if tid == aid:
            targets = [path]
            if aid == "antigravity" and sync_legacy:
                legacy = get_legacy_antigravity_config_path()
                if legacy.is_file() and legacy.resolve() != path.resolve():
                    targets.append(legacy)
            return (name, path, targets)
    raise ValueError(f"Unknown agent_id: {agent_id}")


def install_mcp_connector(
    agent_id: str = "antigravity",
    config_path: Optional[Path] = None,
    sync_legacy: bool = True,
    executable: Optional[str] = None,
    frozen: Optional[bool] = None,
) -> Dict[str, Any]:
    """1-Click install/update `ash-upwork-job-hunter` in Antigravity (or another AI client's) MCP config,
    strictly preserving all other MCP servers."""
    agent_name, primary, targets = _resolve_agent_targets(agent_id, config_path=config_path, sync_legacy=sync_legacy)
    entry = build_mcp_server_entry(executable=executable, frozen=frozen)

    updated_paths: List[str] = []
    for t_path in targets:
        cfg = _read_json_safe(t_path)
        servers = cfg.get("mcpServers")
        if not isinstance(servers, dict):
            servers = {}
        servers[SERVER_KEY] = entry
        cfg["mcpServers"] = servers
        _atomic_write_json_with_backup(t_path, cfg)
        updated_paths.append(str(t_path))

    return {
        "ok": True,
        "installed": True,
        "agent_id": (agent_id or "antigravity").strip().lower(),
        "agent_name": agent_name,
        "server_key": SERVER_KEY,
        "config_path": str(primary),
        "updated_paths": updated_paths,
        "entry": entry,
        "tool_count": EXPECTED_TOOL_COUNT,
        "message": (
            f"Connected Ash Upwork Job Hunter ({EXPECTED_TOOL_COUNT} tools) to {agent_name}! "
            + ("Click Refresh in Antigravity MCP Servers or start a new chat." if agent_id == "antigravity" else f"Restart {agent_name} to load tools.")
        ),
    }


def uninstall_mcp_connector(
    agent_id: str = "antigravity",
    config_path: Optional[Path] = None,
    sync_legacy: bool = True,
) -> Dict[str, Any]:
    """Remove ONLY `ash-upwork-job-hunter` from the target client's MCP config."""
    agent_name, primary, targets = _resolve_agent_targets(agent_id, config_path=config_path, sync_legacy=sync_legacy)

    removed_any = False
    for t_path in targets:
        if not t_path.is_file():
            continue
        cfg = _read_json_safe(t_path)
        servers = cfg.get("mcpServers")
        if isinstance(servers, dict) and SERVER_KEY in servers:
            servers.pop(SERVER_KEY, None)
            cfg["mcpServers"] = servers
            _atomic_write_json_with_backup(t_path, cfg)
            removed_any = True

    return {
        "ok": True,
        "installed": False,
        "agent_id": (agent_id or "antigravity").strip().lower(),
        "agent_name": agent_name,
        "removed": removed_any,
        "config_path": str(primary),
        "message": (
            f"Disconnected Ash Upwork Job Hunter from {agent_name}."
            if removed_any
            else f"Ash Upwork Job Hunter was not registered in {agent_name}."
        ),
    }


def get_mcp_status(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return Antigravity MCP status + status of all detected local AI clients."""
    primary = Path(config_path) if config_path is not None else get_primary_antigravity_config_path()
    cfg = _read_json_safe(primary)
    servers = cfg.get("mcpServers") if isinstance(cfg.get("mcpServers"), dict) else {}
    existing = servers.get(SERVER_KEY)
    installed = isinstance(existing, dict) and not bool(existing.get("disabled", False))
    expected_entry = build_mcp_server_entry()
    preview_entry = existing if isinstance(existing, dict) else expected_entry

    # Detect whether the registered command matches the currently running executable
    command_matches_current = (
        isinstance(existing, dict)
        and str(existing.get("command", "")).lower() == str(expected_entry.get("command", "")).lower()
        and list(existing.get("args") or []) == list(expected_entry.get("args") or [])
    )

    agents: List[Dict[str, Any]] = []
    for aid, name, path in _agent_definitions():
        detected = path.is_file() or path.parent.is_dir()
        data = _read_json_safe(path)
        srv = data.get("mcpServers") if isinstance(data.get("mcpServers"), dict) else {}
        agent_entry = srv.get(SERVER_KEY)
        connected = isinstance(agent_entry, dict) and not bool(agent_entry.get("disabled", False))
        agents.append(
            {
                "id": aid,
                "name": name,
                "config_path": str(path),
                "detected": detected,
                "connected": connected,
            }
        )

    return {
        "installed": installed,
        "needs_resync": installed and not command_matches_current,
        "server_key": SERVER_KEY,
        "config_path": str(primary),
        "command_preview": preview_entry,
        "expected_entry": expected_entry,
        "config_snippet": json.dumps({"mcpServers": {SERVER_KEY: preview_entry}}, indent=2),
        "tool_count": EXPECTED_TOOL_COUNT,
        "health": "connected" if installed else "not_connected",
        "agents": agents,
    }


def test_mcp_stdio_handshake(
    entry: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 20.0,
) -> Dict[str, Any]:
    """Spawn the configured MCP server briefly via stdio, perform JSON-RPC `initialize` + `tools/list`,
    and verify all tools register cleanly with zero stray stdout pollution."""
    if entry is None:
        st = get_mcp_status()
        cfg = st["command_preview"] if st["installed"] else st["expected_entry"]
    else:
        cfg = entry

    cmd = [cfg["command"], *list(cfg.get("args") or [])]
    env = os.environ.copy()
    for k, v in (cfg.get("env") or {}).items():
        env[str(k)] = str(v)

    t0 = time.perf_counter()
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception as exc:
        return {
            "ok": False,
            "latency_ms": int(round((time.perf_counter() - t0) * 1000)),
            "tool_count": 0,
            "tools": [],
            "stray_stdout": [],
            "stderr_tail": str(exc),
            "message": f"Failed to launch MCP server command: {exc}",
        }

    assert proc.stdin is not None and proc.stdout is not None
    try:
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "ash-upwork-selftest", "version": "1.0"},
            },
        }
        notif = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        list_req = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}

        for msg in (init_req, notif, list_req):
            proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        proc.stdin.flush()

        parsed_msgs: List[Dict[str, Any]] = []
        stray_lines: List[str] = []
        deadline = time.perf_counter() + float(timeout_sec)
        while time.perf_counter() < deadline:
            raw_line = proc.stdout.readline()
            if not raw_line:
                break
            ln = raw_line.decode("utf-8", errors="ignore").strip()
            if not ln:
                continue
            try:
                obj = json.loads(ln)
                parsed_msgs.append(obj)
                if obj.get("id") == 2:
                    break
            except Exception:
                stray_lines.append(ln[:160])

        try:
            proc.stdin.close()
        except Exception:
            pass
        latency_ms = int(round((time.perf_counter() - t0) * 1000))
        err_bytes = b""
        try:
            proc.kill()
            if proc.stderr is not None:
                err_bytes = proc.stderr.read()
        except Exception:
            pass

        init_resp = next((m for m in parsed_msgs if m.get("id") == 1), None)
        tools_resp = next((m for m in parsed_msgs if m.get("id") == 2), None)
        tools = ((tools_resp or {}).get("result") or {}).get("tools") or []
        tool_names = [str(t.get("name")) for t in tools if isinstance(t, dict) and t.get("name")]

        ok = bool(init_resp and "result" in init_resp and len(tool_names) >= EXPECTED_TOOL_COUNT and not stray_lines)
        return {
            "ok": ok,
            "latency_ms": latency_ms,
            "tool_count": len(tool_names),
            "tools": tool_names,
            "stray_stdout": stray_lines,
            "stderr_tail": err_bytes.decode("utf-8", errors="ignore")[-400:],
            "message": (
                f"MCP stdio handshake OK — {len(tool_names)} tools registered in {latency_ms}ms."
                if ok
                else f"MCP handshake failed (tools={len(tool_names)}/{EXPECTED_TOOL_COUNT}, stray={len(stray_lines)})."
            ),
        }
    finally:
        try:
            proc.kill()
        except Exception:
            pass
