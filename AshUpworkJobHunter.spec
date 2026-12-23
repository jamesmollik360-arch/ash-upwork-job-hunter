# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve()

# Bundle frontend/, assets/ (app_icon.png, icon.ico, splash_banner.webp), training/, and version.json
bundled_datas = [
    (str(ROOT / "frontend"), "frontend"),
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "training"), "training"),
    (str(ROOT / "version.json"), "."),
]
bundled_datas += collect_data_files("webview")
bundled_datas += collect_data_files("clr_loader")
bundled_datas += collect_data_files("pythonnet")
bundled_datas += collect_data_files("tzdata")
bundled_datas += collect_data_files("certifi")

hidden_imports = [
    "version",
    "backend",
    "backend.paths",
    "backend.config_manager",
    "backend.database",
    "backend.filters",
    "backend.mcp_discovery",
    "backend.mcp_wizard",
    "backend.mcp_server",
    "backend.antigravity_mcp_installer",
    "backend.upwork_client",
    "backend.training_engine",
    "backend.gemini_service",
    "backend.notifications",
    "backend.sync_service",
    "backend.cloud_sync",
    "backend.scheduler",
    "backend.updater_bridge",
    "backend.splash",
    "backend.server",
    "tkinter",
    "PIL._tkinter_finder",
    "uvicorn",
    "fastapi",
    "starlette",
    "pydantic",
    "apscheduler",
    "mcp",
    "mcp_types",
    "google",
    "google.genai",
    "webview",
    "clr",
    "pythonnet",
    "clr_loader",
    "bottle",
    "proxy_tools",
    "pystray",
    "winotify",
    "PIL",
    "httpx",
    "httpx2",
    "httpcore",
    "httpcore2",
    "anyio._backends._asyncio",
    "sqlite3",
    "dateutil",
]

hidden_imports += collect_submodules("uvicorn")
hidden_imports += collect_submodules("fastapi")
hidden_imports += collect_submodules("apscheduler")
hidden_imports += collect_submodules("mcp", filter=lambda name: not name.startswith("mcp.cli"))
hidden_imports += collect_submodules("google.genai")
hidden_imports += collect_submodules("webview")
hidden_imports += collect_submodules("pystray")

block_cipher = None

a = Analysis(
    [str(ROOT / "desktop_app.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=bundled_datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

icon_file = ROOT / "assets" / "icon.ico"

# --onedir build (fast startup, fewer antivirus false positives)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AshUpworkJobHunter",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # --noconsole native desktop app
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_file) if icon_file.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AshUpworkJobHunter",
)
