"""
Ash Upwork Job Hunter — Native Windows Desktop Application Shell.

Architecture:
  - Immediately displays the frameless rounded-corner (16px) splash screen on launch
    while initializing SQLite, Portfolio & Training Center, and embedded FastAPI + Uvicorn
    on 127.0.0.1:8000 (also Cloudflare Tunnel ready).
  - Smoothly closes the splash screen and opens the native PyWebView desktop window
    (1320x840, resizable, Upwork light theme background #FFFFFF, custom icon, optional
    minimize-to-system-tray via pystray).
"""
from __future__ import annotations

import ctypes
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, quote, urlparse

# Ensure project root is on sys.path during unfrozen dev execution
if not getattr(sys, "frozen", False):
    _root = str(Path(__file__).resolve().parent)
    if _root not in sys.path:
        sys.path.insert(0, _root)

# Early --mcp stdio mode check BEFORE touching stdout or importing GUI/splash libraries
if "--mcp" in sys.argv[1:]:
    from backend.mcp_server import run_stdio_mcp_server

    run_stdio_mcp_server()
    sys.exit(0)

# Prevent --noconsole PyInstaller stdout/stderr=None errors in child libraries
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import uvicorn
import webview

from backend.config_manager import load_config
from backend.database import init_db
from backend.notifications import register_focus_protocol, register_tray_notifier
from backend.paths import get_icon_ico_path, get_icon_png_path, get_user_data_dir
from backend.server import app as fastapi_app, register_focus_window_handler
from backend.splash import AppSplashScreen
from version import APP_NAME

HOST = "127.0.0.1"
PORT = 8000
APP_TITLE = APP_NAME
APP_URL = f"http://{HOST}:{PORT}"


class DesktopBridge:
    """JS API exposed as window.pywebview.api inside the native window."""

    def open_external(self, url: str) -> bool:
        if isinstance(url, str) and (url.startswith("https://") or url.startswith("http://")):
            webbrowser.open(url)
            return True
        return False


def _set_windows_app_id() -> None:
    """Set explicit AppUserModelID so Windows taskbar displays our custom icon cleanly."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AshUpworkJobHunter.Desktop.App.1")
    except Exception:
        pass


def _is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def _wait_for_server(url: str, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    health_url = f"{url}/api/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.12)
    return False


def _start_uvicorn_thread() -> Optional[uvicorn.Server]:
    if _is_port_in_use(HOST, PORT):
        return None
    config = uvicorn.Config(
        fastapi_app,
        host=HOST,
        port=PORT,
        log_config=None,
        access_log=False,
    )
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, name="ash-fastapi-server", daemon=True)
    t.start()
    return server


class SystemTrayController:
    """Optional minimize-to-system-tray controller using pystray + Pillow."""

    def __init__(self, window: webview.Window, on_quit):
        self.window = window
        self.on_quit = on_quit
        self._icon = None
        self._thread: Optional[threading.Thread] = None
        self._quitting = False

    def is_quitting(self) -> bool:
        return self._quitting

    def show_window(self) -> None:
        try:
            self.window.show()
            self.window.restore()
        except Exception:
            pass

    def trigger_scan_now(self) -> None:
        def _req():
            try:
                req = urllib.request.Request(f"{APP_URL}/api/scan/now", method="POST")
                urllib.request.urlopen(req, timeout=5.0)
            except Exception:
                pass
        threading.Thread(target=_req, daemon=True).start()

    def quit_app(self) -> None:
        self._quitting = True
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                pass
        self.on_quit()
        try:
            self.window.destroy()
        except Exception:
            pass

    def start_tray(self) -> None:
        if self._icon is not None:
            return
        try:
            import pystray
            from PIL import Image

            icon_path = get_icon_png_path()
            if icon_path.exists():
                image = Image.open(str(icon_path))
            else:
                image = Image.new("RGB", (64, 64), (20, 168, 0))

            menu = pystray.Menu(
                pystray.MenuItem(f"Open {APP_TITLE}", lambda _i, _m: self.show_window(), default=True),
                pystray.MenuItem("Scan Now", lambda _i, _m: self.trigger_scan_now()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit", lambda _i, _m: self.quit_app()),
            )
            self._icon = pystray.Icon("AshUpworkJobHunter", image, APP_TITLE, menu)
            self._thread = threading.Thread(target=self._icon.run, name="ash-tray", daemon=True)
            self._thread.start()
        except Exception:
            self._icon = None

    def show_balloon(self, title: str, message: str) -> bool:
        """Display a native Windows system tray balloon via the active pystray icon (Tier 2)."""
        if self._icon is None:
            return False
        try:
            self._icon.notify(message[:240], title[:63])
            return True
        except Exception:
            return False


def _bootstrap_with_splash(report_progress) -> Optional[uvicorn.Server]:
    report_progress("Loading configuration & user data...", 18)
    get_user_data_dir()
    load_config()
    time.sleep(0.18)

    report_progress("Loading SQLite database...", 42)
    init_db()
    time.sleep(0.18)

    report_progress("Loading Portfolio & Training Center...", 68)
    from backend.gemini_service import get_static_system_instruction

    get_static_system_instruction()
    time.sleep(0.16)

    report_progress("Starting local server...", 88)
    server = _start_uvicorn_thread()
    _wait_for_server(APP_URL, timeout=20.0)

    report_progress(f"Launching {APP_TITLE}...", 100)
    time.sleep(0.20)
    return server


def _handle_focus_cli_arg() -> bool:
    """
    If launched via `ashupwork://focus?job_id=...&tab=...` from a Windows toast click
    and the main instance is already running on 127.0.0.1:8000, focus it and exit fast.
    """
    if "--focus-url" not in sys.argv:
        return False
    try:
        idx = sys.argv.index("--focus-url")
        raw_url = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else ""
    except Exception:
        raw_url = ""

    parsed = urlparse(raw_url)
    qs = parse_qs(parsed.query)
    job_id = (qs.get("job_id") or [""])[0]
    tab = (qs.get("tab") or ["feed"])[0]

    if _is_port_in_use(HOST, PORT):
        try:
            focus_endpoint = f"{APP_URL}/api/desktop/focus?job_id={quote(job_id)}&tab={quote(tab)}"
            urllib.request.urlopen(focus_endpoint, timeout=3.0)
            return True
        except Exception:
            pass
    return False


def _bring_window_to_foreground(window: webview.Window) -> None:
    """Restore from minimized/system-tray state and bring native window to front."""
    try:
        window.show()
        window.restore()
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.FindWindowW(None, APP_TITLE)
            if hwnd:
                SW_RESTORE = 9
                user32.ShowWindow(hwnd, SW_RESTORE)
                user32.SetForegroundWindow(hwnd)
        except Exception:
            pass


def main() -> None:
    if _handle_focus_cli_arg():
        return

    _set_windows_app_id()
    register_focus_protocol()

    # Show frameless rounded splash screen while backend & SQLite initialize
    server: Optional[uvicorn.Server] = None
    try:
        splash = AppSplashScreen(init_worker=_bootstrap_with_splash)
        server = splash.run()
    except Exception:
        # Fallback cleanly if Tkinter/display cannot show splash
        get_user_data_dir()
        init_db()
        server = _start_uvicorn_thread()
        _wait_for_server(APP_URL, timeout=20.0)

    bridge = DesktopBridge()
    icon_path = get_icon_ico_path()

    window = webview.create_window(
        title=APP_TITLE,
        url=APP_URL,
        width=1320,
        height=840,
        min_size=(980, 680),
        resizable=True,
        background_color="#FFFFFF",
        js_api=bridge,
    )

    def _shutdown_server() -> None:
        if server is not None:
            server.should_exit = True

    tray = SystemTrayController(window=window, on_quit=_shutdown_server)
    tray.start_tray()
    register_tray_notifier(tray.show_balloon)
    register_focus_window_handler(lambda: _bring_window_to_foreground(window))

    def _on_closing() -> bool:
        if tray.is_quitting():
            return True
        try:
            cfg = load_config()
            if cfg.minimize_to_tray and tray._icon is not None:
                window.hide()
                return False
        except Exception:
            pass
        return True

    window.events.closing += _on_closing

    try:
        start_kwargs = {"debug": False}
        if icon_path.exists():
            start_kwargs["icon"] = str(icon_path)
        webview.start(**start_kwargs)
    except TypeError:
        webview.start(debug=False)
    finally:
        if tray._icon is not None:
            try:
                tray._icon.stop()
            except Exception:
                pass
        _shutdown_server()


if __name__ == "__main__":
    main()
