r"""
Auto-discovery for local Upwork MCP server configurations across:
  - %APPDATA%\Claude\claude_desktop_config.json
  - %USERPROFILE%\.gemini\antigravity\mcp_config.json
  - %USERPROFILE%\.claude.json
  - %USERPROFILE%\.claude\settings.json
  - %USERPROFILE%\.cursor\mcp.json
  - %USERPROFILE%\.codeium\windsurf\mcp_config.json
  - Local project configs (.mcp.json, mcp_config.json)

Defaults to 1-Click Official Upwork Sign-In via `mcp-remote` (`https://mcp.upwork.com/mcp`)
and supports parsing pasted MCP JSON snippets inside the optional Advanced MCP Config panel.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from backend.config_manager import McpConfig, OFFICIAL_UPWORK_MCP_URL
from backend.paths import get_bundle_root


def _candidate_config_paths() -> list[Path]:
    appdata = Path(os.environ.get("APPDATA", "")) if os.environ.get("APPDATA") else None
    home = Path.home()
    root = get_bundle_root()

    paths: list[Path] = []
    if appdata:
        paths.append(appdata / "Claude" / "claude_desktop_config.json")
        paths.append(appdata / "Cursor" / "User" / "globalStorage" / "mcp.json")
    paths.extend(
        [
            home / ".gemini" / "antigravity" / "mcp_config.json",
            home / ".claude.json",
            home / ".claude" / "settings.json",
            home / ".cursor" / "mcp.json",
            home / ".codeium" / "windsurf" / "mcp_config.json",
            root / ".mcp.json",
            root / "mcp_config.json",
            root.parent / ".mcp.json",
            root.parent / "mcp_config.json",
        ]
    )
    seen: set[str] = set()
    unique: list[Path] = []
    for p in paths:
        key = str(p).lower()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def _looks_like_upwork_server(name: str, entry: dict[str, Any]) -> bool:
    haystack = " ".join(
        [
            str(name),
            str(entry.get("command", "")),
            " ".join(str(a) for a in (entry.get("args") or [])),
            str(entry.get("url", "")),
            str(entry.get("serverUrl", "")),
            str(entry.get("httpUrl", "")),
        ]
    ).lower()
    return "upwork" in haystack


def _parse_server_entry(name: str, entry: dict[str, Any], source_path: str = "") -> McpConfig:
    url = str(
        entry.get("url")
        or entry.get("serverUrl")
        or entry.get("httpUrl")
        or ""
    ).strip()
    command = str(entry.get("command") or "").strip()
    args = [str(a) for a in (entry.get("args") or [])]
    env = {str(k): str(v) for k, v in (entry.get("env") or {}).items()}
    headers = {str(k): str(v) for k, v in (entry.get("headers") or {}).items()}

    if command:
        return McpConfig(
            transport="stdio",
            server_name=name or "upwork",
            command=command,
            args=args,
            env=env,
            url="",
            headers={},
            source_path=source_path,
        )

    if url:
        # Official Upwork MCP URL uses mcp-remote unless custom auth headers are provided
        if "mcp.upwork.com" in url.lower() and not headers:
            return McpConfig(
                transport="mcp_remote",
                server_name=name or "upwork-official",
                url=url,
                source_path=source_path or "Official Upwork Sign-In (mcp-remote)",
            )
        return McpConfig(
            transport="http",
            server_name=name or "upwork",
            command="",
            args=[],
            env={},
            url=url,
            headers=headers,
            source_path=source_path,
        )

    return McpConfig(
        transport="mcp_remote",
        server_name="upwork-official",
        url=OFFICIAL_UPWORK_MCP_URL,
        source_path=source_path or "Official Upwork Sign-In (mcp-remote)",
    )


def auto_discover_upwork_mcp() -> dict[str, Any]:
    """Scan local Claude/Antigravity/Cursor configs; fall back to official mcp-remote."""
    scanned: list[str] = []
    candidates: list[dict[str, Any]] = []

    for path in _candidate_config_paths():
        scanned.append(str(path))
        if not path.exists() or not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue

        for key in ("mcpServers", "mcp_servers", "servers"):
            servers = data.get(key)
            if isinstance(servers, dict):
                for srv_name, srv_cfg in servers.items():
                    if isinstance(srv_cfg, dict) and _looks_like_upwork_server(srv_name, srv_cfg):
                        cfg = _parse_server_entry(srv_name, srv_cfg, str(path))
                        candidates.append(
                            {
                                "source": str(path),
                                "server_name": srv_name,
                                "config": cfg.model_dump(),
                            }
                        )

        projects = data.get("projects")
        if isinstance(projects, dict):
            for proj_path, proj_cfg in projects.items():
                if not isinstance(proj_cfg, dict):
                    continue
                proj_servers = proj_cfg.get("mcpServers")
                if isinstance(proj_servers, dict):
                    for srv_name, srv_cfg in proj_servers.items():
                        if isinstance(srv_cfg, dict) and _looks_like_upwork_server(srv_name, srv_cfg):
                            cfg = _parse_server_entry(srv_name, srv_cfg, f"{path} ({proj_path})")
                            candidates.append(
                                {
                                    "source": f"{path} ({proj_path})",
                                    "server_name": srv_name,
                                    "config": cfg.model_dump(),
                                }
                            )

    if candidates:
        stdio_matches = [c for c in candidates if c["config"]["transport"] == "stdio"]
        chosen = stdio_matches[0] if stdio_matches else candidates[0]
        return {
            "found": True,
            "scanned_paths": scanned,
            "detected_source": chosen["source"],
            "config": chosen["config"],
            "candidates": candidates,
            "message": f"Detected Upwork MCP server '{chosen['server_name']}' from {chosen['source']}",
        }

    default_cfg = McpConfig(
        transport="mcp_remote",
        server_name="upwork-official",
        url=OFFICIAL_UPWORK_MCP_URL,
        source_path="Official Upwork Sign-In (mcp-remote)",
    )
    return {
        "found": False,
        "scanned_paths": scanned,
        "detected_source": "Official Upwork Sign-In (mcp-remote)",
        "config": default_cfg.model_dump(),
        "candidates": [],
        "message": (
            "No custom local Upwork MCP found in Claude/Antigravity configs. "
            "Configured 1-Click Official Upwork Sign-In via mcp-remote (https://mcp.upwork.com/mcp)."
        ),
    }


def parse_manual_mcp_json(raw_json: str) -> McpConfig:
    """
    Parse custom MCP JSON pasted in Advanced MCP Config:
      - {"mcpServers": {"upwork": {"command": "...", "args": [...], "env": {...}}}}
      - {"command": "...", "args": [...], "env": {...}}
      - {"url": "https://...", "headers": {...}}
      - Full McpConfig JSON
    """
    data = json.loads(raw_json)
    if not isinstance(data, dict):
        raise ValueError("MCP JSON must be a JSON object.")

    if "transport" in data and data["transport"] in ("mcp_remote", "stdio", "http"):
        return McpConfig.model_validate(data)

    if any(k in data for k in ("command", "url", "serverUrl", "httpUrl")):
        return _parse_server_entry(str(data.get("server_name") or "upwork"), data, "Advanced Manual JSON")

    servers = data.get("mcpServers") or data.get("mcp_servers") or data.get("servers")
    if isinstance(servers, dict) and servers:
        for name, entry in servers.items():
            if isinstance(entry, dict) and _looks_like_upwork_server(name, entry):
                return _parse_server_entry(name, entry, "Advanced Manual JSON")
        first_name, first_entry = next(iter(servers.items()))
        if isinstance(first_entry, dict):
            return _parse_server_entry(first_name, first_entry, "Advanced Manual JSON")

    if len(data) == 1:
        only_name, only_val = next(iter(data.items()))
        if isinstance(only_val, dict) and any(k in only_val for k in ("command", "url", "serverUrl", "httpUrl")):
            return _parse_server_entry(only_name, only_val, "Advanced Manual JSON")

    raise ValueError(
        "Could not find 'command' or 'url' in the provided MCP JSON. "
        'Example: {"command": "cmd", "args": ["/c", "npx", "-y", "mcp-remote", "https://mcp.upwork.com/mcp"]}'
    )
