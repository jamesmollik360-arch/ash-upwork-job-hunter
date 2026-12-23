r"""
Bulletproof 3-Tier Windows 10/11 Notification & Bundled WAV Chime Engine.

3-Tier Automatic Fallback Chain (so notifications never hard-fail on restricted PCs):
  1. Native Windows 10/11 WinRT Toast via explicit full path
     `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe` with
     `-NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand <UTF-16LE Base64>`
     and `CREATE_NO_WINDOW` (immune to PATH gaps, ExecutionPolicy restrictions, and
     Unicode/Bangla quoting bugs), using a persistent icon copied under
     `%APPDATA%\AshUpworkJobHunter\` and automatic AUMID fallback.
  2. Classic Windows System Tray Balloon (`pystray` `icon.notify()` when active, or
     Win32 `Shell_NotifyIconW` / `System.Windows.Forms.NotifyIcon` balloon tooltip).
  3. In-app desktop toast banner via SSE (`desktop_notification` event).

Sound Decoupling:
  - Custom bundled `assets/upwork_notify.wav` plays via `winsound` in its own isolated
    `try/except` block so a toast error never silences the chime.
"""
from __future__ import annotations

import base64
import ctypes
import logging
import os
import shutil
import subprocess
import sys
import threading
import traceback
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

from backend.config_manager import load_config
from backend.paths import (
    get_icon_ico_path,
    get_icon_png_path,
    get_notify_wav_path,
    get_user_data_dir,
)
from version import APP_NAME

try:
    import winsound
except ImportError:
    winsound = None  # type: ignore[assignment]

FOCUS_PROTOCOL_SCHEME = "ashupwork"
APP_USER_MODEL_ID = "AshUpworkJobHunter.Desktop.App.1"
FALLBACK_PS_AUMID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

_TRAY_NOTIFIER: Optional[Callable[[str, str], bool]] = None
_IN_APP_NOTIFIER: Optional[Callable[[dict[str, Any]], None]] = None
_LOGGER: Optional[logging.Logger] = None
_LOG_LOCK = threading.Lock()


def get_notifications_log_path() -> Path:
    return get_user_data_dir() / "notifications.log"


def _get_logger() -> logging.Logger:
    global _LOGGER
    with _LOG_LOCK:
        if _LOGGER is not None:
            return _LOGGER
        logger = logging.getLogger("ash_upwork_notifications")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        try:
            log_path = get_notifications_log_path()
            log_path.parent.mkdir(parents=True, exist_ok=True)
            fh = logging.FileHandler(str(log_path), encoding="utf-8")
            fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
            logger.addHandler(fh)
        except Exception:
            pass
        _LOGGER = logger
        return logger


def register_tray_notifier(fn: Optional[Callable[[str, str], bool]]) -> None:
    """Register active pystray balloon notifier from desktop_app.py (Tier 2)."""
    global _TRAY_NOTIFIER
    _TRAY_NOTIFIER = fn


def register_in_app_notifier(fn: Optional[Callable[[dict[str, Any]], None]]) -> None:
    """Register SSE in-app banner broadcast callback from server.py (Tier 3)."""
    global _IN_APP_NOTIFIER
    _IN_APP_NOTIFIER = fn


def _xml_safe(text: str, max_len: int = 240) -> str:
    cleaned = (text or "").replace("\r", " ").replace("\n", " ").strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "..."
    return xml_escape(cleaned, {'"': "&quot;", "'": "&apos;"})


def _xml_safe_url(url: str) -> str:
    return xml_escape((url or "").strip(), {'"': "&quot;", "'": "&apos;"})


def _resolve_powershell_exe() -> str:
    """Resolve explicit full path to Windows PowerShell 5.1 (never bare 'powershell' in PATH)."""
    sys_root = os.environ.get("SystemRoot") or os.environ.get("WINDIR") or r"C:\Windows"
    candidates = [
        Path(sys_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe",
        Path(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"),
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    found = shutil.which("powershell.exe") or shutil.which("powershell")
    if found:
        return found
    raise FileNotFoundError(
        f"Windows PowerShell not found at {candidates[0]} or in PATH."
    )


def get_persistent_notify_icon(ext: str = "png") -> Optional[Path]:
    """
    Copy the bundled app icon to a persistent %APPDATA%\\AshUpworkJobHunter\\ path
    so Windows Toast XML never references a temporary PyInstaller _MEIPASS directory.
    Returns None cleanly if no icon file is available.
    """
    src = get_icon_png_path() if ext == "png" else get_icon_ico_path()
    if not src.is_file():
        return None
    try:
        dest = get_user_data_dir() / f"notify_icon.{ext}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        src_stat = src.stat()
        needs_copy = (
            not dest.is_file()
            or dest.stat().st_size != src_stat.st_size
            or int(dest.stat().st_mtime) < int(src_stat.st_mtime)
        )
        if needs_copy:
            shutil.copy2(str(src), str(dest))
        return dest.resolve() if dest.is_file() else None
    except Exception:
        return src.resolve() if src.is_file() else None


def register_app_user_model_id() -> bool:
    """
    Register per-user HKCU\\Software\\Classes\\AppUserModelId\\AshUpworkJobHunter.Desktop.App.1
    (zero admin rights) so Windows 10/11 ToastNotificationManager displays our app name & icon
    even when launched outside the Start Menu shortcut.
    """
    if sys.platform != "win32":
        return False
    try:
        import winreg

        key_path = rf"Software\Classes\AppUserModelId\{APP_USER_MODEL_ID}"
        icon_png = get_persistent_notify_icon("png")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(key, "IconBackgroundColor", 0, winreg.REG_SZ, "FF0F1110")
            if icon_png and icon_png.is_file():
                winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, str(icon_png))
        return True
    except Exception as exc:
        _get_logger().warning("AUMID registry registration skipped: %s", exc)
        return False


def build_focus_protocol_url(job_id: str = "", tab: str = "feed") -> str:
    if job_id:
        return f"{FOCUS_PROTOCOL_SCHEME}://focus?job_id={quote(str(job_id))}&tab={quote(tab)}"
    return f"{FOCUS_PROTOCOL_SCHEME}://focus?tab={quote(tab)}"


def register_focus_protocol() -> bool:
    """
    Register per-user HKCU\\Software\\Classes\\ashupwork URL protocol (zero admin rights)
    and our AppUserModelId so clicking a Windows toast brings Ash Upwork Job Hunter straight
    to the foreground on the target job without opening a browser tab.
    """
    if sys.platform != "win32":
        return False
    register_app_user_model_id()
    try:
        import winreg

        if getattr(sys, "frozen", False):
            cmd = f'"{sys.executable}" --focus-url "%1"'
        else:
            py_exe = Path(sys.executable)
            pyw_exe = py_exe.with_name("pythonw.exe")
            runner = str(pyw_exe if pyw_exe.exists() else py_exe)
            script = str(Path(__file__).resolve().parent.parent / "desktop_app.py")
            cmd = f'"{runner}" "{script}" --focus-url "%1"'

        base = rf"Software\Classes\{FOCUS_PROTOCOL_SCHEME}"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f"URL:{APP_NAME} Protocol")
            winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")

        ico = get_persistent_notify_icon("ico") or get_icon_ico_path()
        if ico and ico.exists():
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{base}\DefaultIcon") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{ico}",0')

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{base}\shell\open\command") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, cmd)
        return True
    except Exception as exc:
        _get_logger().warning("Focus protocol registration skipped: %s", exc)
        return False


def play_notification_sound(force: bool = False) -> bool:
    """
    Play bundled assets/upwork_notify.wav asynchronously via built-in winsound.
    Completely decoupled in its own try/except so sound and toast never break each other.
    """
    if sys.platform != "win32" or winsound is None:
        return False
    if not force:
        try:
            if not load_config().sound_enabled:
                return False
        except Exception:
            pass

    try:
        wav_path = get_notify_wav_path()
        if not wav_path.is_file():
            return False
        winsound.PlaySound(
            str(wav_path),
            winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
        )
        return True
    except Exception as exc:
        _get_logger().warning("winsound chime error: %s", exc)
        return False


def sanitize_ntfy_topic(raw: str) -> str:
    t = (raw or "").strip()
    for prefix in ("https://ntfy.sh/", "http://ntfy.sh/", "ntfy.sh/"):
        if t.lower().startswith(prefix):
            t = t[len(prefix):]
    return t.strip("/")


def send_ntfy_push(
    title: str,
    message: str,
    click_url: str = "",
    action_label: str = "",
    action_url: str = "",
    priority: str = "high",
    force_topic: str = "",
) -> bool:
    """Send optional lightweight mobile push alert via ntfy.sh."""
    topic = sanitize_ntfy_topic(force_topic or load_config().ntfy_topic)
    if not topic:
        return False

    endpoint = f"https://ntfy.sh/{quote(topic, safe='')}"
    ascii_title = (
        (title or APP_NAME).replace("•", "-").encode("ascii", "ignore").decode("ascii").strip()
        or APP_NAME
    )

    headers: dict[str, str] = {
        "Title": ascii_title[:120],
        "Priority": priority,
        "Tags": "briefcase,green_circle",
        "Content-Type": "text/plain; charset=utf-8",
    }
    if click_url and click_url.startswith("http"):
        headers["Click"] = click_url
    if action_label and action_url and action_url.startswith("http"):
        safe_lbl = action_label.replace(";", "").replace(",", "")
        headers["Actions"] = f"view, {safe_lbl}, {action_url}"

    def _post() -> None:
        try:
            req = urllib.request.Request(
                endpoint,
                data=(message or "").encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8.0):
                pass
        except Exception:
            pass

    threading.Thread(target=_post, name="ntfy-push", daemon=True).start()
    return True


def send_test_ntfy_push(topic_override: str = "") -> dict[str, Any]:
    topic = sanitize_ntfy_topic(topic_override or load_config().ntfy_topic)
    if not topic:
        return {"ok": False, "message": "Enter an ntfy.sh topic first."}
    ok = send_ntfy_push(
        title="New Matching Job - Fixed $120",
        message="YouTube Documentary Video Editor - United Kingdom • 16 Connects (Test push from Ash Upwork Job Hunter)",
        action_label="Open Apply Page",
        action_url="https://www.upwork.com/nx/find-work/best-matches",
        priority="high",
        force_topic=topic,
    )
    return {"ok": ok, "topic": topic, "message": f"Sent test push to ntfy.sh/{topic}."}


# ---------------- Tier 1: Hardened Native Windows WinRT Toast (-EncodedCommand) ----------------

def _build_toast_xml(
    title: str,
    message: str,
    icon_path: Optional[Path],
    launch_url: str,
    action_label: str = "",
    action_url: str = "",
) -> str:
    safe_title = _xml_safe(title or APP_NAME, max_len=120)
    safe_msg = _xml_safe(message or "", max_len=260)
    safe_launch = _xml_safe_url(launch_url or build_focus_protocol_url())

    image_node = ""
    if icon_path and icon_path.is_file():
        icon_uri = _xml_safe_url(icon_path.resolve().as_uri())
        image_node = f'<image placement="appLogoOverride" hint-crop="circle" src="{icon_uri}" />'

    actions_node = ""
    if action_label and action_url:
        actions_node = (
            "<actions>"
            f'<action content="{_xml_safe(action_label, max_len=40)}" '
            f'arguments="{_xml_safe_url(action_url)}" activationType="protocol" />'
            "</actions>"
        )

    return (
        f'<toast duration="short" activationType="protocol" launch="{safe_launch}">'
        "<visual>"
        '<binding template="ToastGeneric">'
        f"{image_node}"
        f"<text>{safe_title}</text>"
        f"<text>{safe_msg}</text>"
        "</binding>"
        "</visual>"
        '<audio silent="true" />'
        f"{actions_node}"
        "</toast>"
    )


def _run_ps_encoded(ps_script: str, timeout: float = 12.0) -> subprocess.CompletedProcess[str]:
    ps_exe = _resolve_powershell_exe()
    encoded = base64.b64encode(ps_script.encode("utf-16le")).decode("ascii")
    return subprocess.run(
        [
            ps_exe,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-EncodedCommand",
            encoded,
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )


def _tier1_winrt_toast(
    title: str,
    message: str,
    launch_url: str = "",
    action_label: str = "",
    action_url: str = "",
) -> tuple[bool, str]:
    """
    Tier 1: Native Windows 10/11 WinRT Toast via explicit full powershell.exe + UTF-16LE Base64
    `-EncodedCommand` + `CREATE_NO_WINDOW` + automatic AUMID fallback.
    """
    register_app_user_model_id()
    icon_path = get_persistent_notify_icon("png")
    toast_xml = _build_toast_xml(
        title=title,
        message=message,
        icon_path=icon_path,
        launch_url=launch_url,
        action_label=action_label,
        action_url=action_url,
    )
    xml_b64 = base64.b64encode(toast_xml.encode("utf-8")).decode("ascii")

    # Decode XML from UTF-8 Base64 inside PowerShell so Bangla/Unicode/quotes NEVER break syntax
    ps_script = f"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xmlBytes = [System.Convert]::FromBase64String('{xml_b64}')
$xmlText = [System.Text.Encoding]::UTF8.GetString($xmlBytes)
$doc = New-Object Windows.Data.Xml.Dom.XmlDocument
$doc.LoadXml($xmlText)
$toast = [Windows.UI.Notifications.ToastNotification]::new($doc)
$primaryAumid = '{APP_USER_MODEL_ID}'
$fallbackAumid = '{FALLBACK_PS_AUMID}'
try {{
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($primaryAumid)
    $notifier.Show($toast)
    Write-Output "OK:$primaryAumid"
}} catch {{
    $firstErr = $_.Exception.Message
    try {{
        $notifier2 = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($fallbackAumid)
        $notifier2.Show($toast)
        Write-Output "OK:$fallbackAumid (fallback after: $firstErr)"
    }} catch {{
        Write-Error ("WinRT Toast failed on primary (" + $primaryAumid + ": " + $firstErr + ") and fallback (" + $fallbackAumid + ": " + $_.Exception.Message + ")")
        exit 1
    }}
}}
""".strip()

    proc = _run_ps_encoded(ps_script, timeout=12.0)
    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()
    if proc.returncode == 0 and "OK:" in stdout:
        return True, stdout
    err = stderr or stdout or f"PowerShell exited with code {proc.returncode}"
    return False, err


# ---------------- Tier 2: Classic Windows System Tray Balloon ----------------

def _tier2_tray_balloon(title: str, message: str) -> tuple[bool, str]:
    """
    Tier 2: Classic Windows System Tray Balloon tooltip.
      - Prefers active `pystray` icon registered by desktop_app.py (zero-overhead native Shell_NotifyIcon).
      - Falls back to a transient Windows Forms `NotifyIcon` balloon via explicit full powershell.exe.
    """
    # 2a. Active pystray icon balloon (fast, pure Win32 Shell_NotifyIconW)
    if _TRAY_NOTIFIER is not None:
        try:
            ok = bool(_TRAY_NOTIFIER(title, message))
            if ok:
                return True, "Shown via active pystray system tray balloon"
        except Exception as exc:
            _get_logger().warning("pystray balloon attempt failed: %s", exc)

    # 2b. Standalone Windows Forms NotifyIcon balloon (works even without pystray active)
    title_b64 = base64.b64encode((title or APP_NAME)[:63].encode("utf-8")).decode("ascii")
    msg_b64 = base64.b64encode((message or "")[:250].encode("utf-8")).decode("ascii")
    ico_path = get_persistent_notify_icon("ico")
    ico_b64 = base64.b64encode(str(ico_path).encode("utf-8")).decode("ascii") if ico_path else ""

    ps_script = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$t = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{title_b64}'))
$m = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{msg_b64}'))
$icoPath = if ('{ico_b64}' -ne '') {{ [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{ico_b64}')) }} else {{ '' }}
$ni = New-Object System.Windows.Forms.NotifyIcon
if ($icoPath -and (Test-Path -LiteralPath $icoPath)) {{
    $ni.Icon = New-Object System.Drawing.Icon($icoPath)
}} else {{
    $ni.Icon = [System.Drawing.SystemIcons]::Information
}}
$ni.BalloonTipIcon = [System.Windows.Forms.ToolTipIcon]::Info
$ni.BalloonTipTitle = $t
$ni.BalloonTipText = $m
$ni.Visible = $true
$ni.ShowBalloonTip(5000)
Start-Sleep -Milliseconds 900
$ni.Visible = $false
$ni.Dispose()
Write-Output 'OK:winforms_balloon'
""".strip()

    proc = _run_ps_encoded(ps_script, timeout=12.0)
    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()
    if proc.returncode == 0 and "OK:" in stdout:
        return True, "Shown via Windows NotifyIcon tray balloon"
    return False, stderr or stdout or f"Tray balloon exited with code {proc.returncode}"


# ---------------- Tier 3: In-App Desktop Banner via SSE ----------------

def _tier3_in_app_sse(
    title: str,
    message: str,
    action_label: str = "",
    action_url: str = "",
) -> tuple[bool, str]:
    if _IN_APP_NOTIFIER is None:
        return False, "In-app SSE notifier is not registered"
    try:
        _IN_APP_NOTIFIER(
            {
                "title": title,
                "message": message,
                "action_label": action_label,
                "action_url": action_url,
                "backend": "in_app_sse",
            }
        )
        return True, "Delivered via in-app SSE banner"
    except Exception as exc:
        return False, str(exc)


# ---------------- Unified Dispatcher ----------------

def _dispatch_3tier_sync(
    title: str,
    message: str,
    launch_url: str = "",
    action_label: str = "",
    action_url: str = "",
) -> dict[str, Any]:
    """Execute Tier 1 -> Tier 2 -> Tier 3 with full per-tier diagnostics & logging."""
    logger = _get_logger()
    attempts: list[dict[str, Any]] = []

    # Optional COM initialization on worker threads for WinRT / Shell safety
    com_inited = False
    if sys.platform == "win32":
        try:
            hr = ctypes.windll.ole32.CoInitializeEx(None, 0x0)  # COINIT_MULTITHREADED
            com_inited = hr in (0, 1)
        except Exception:
            pass

    try:
        # Tier 1: Native Windows 10/11 WinRT Toast
        try:
            ok1, detail1 = _tier1_winrt_toast(
                title=title,
                message=message,
                launch_url=launch_url,
                action_label=action_label,
                action_url=action_url,
            )
            attempts.append({"backend": "winrt_powershell_toast", "ok": ok1, "detail": detail1})
            if ok1:
                logger.info("Notification delivered via winrt_powershell_toast: %s", detail1)
                return {"ok": True, "backend": "winrt_powershell_toast", "attempts": attempts, "error": ""}
            logger.warning("Tier 1 winrt_powershell_toast failed: %s", detail1)
        except Exception as exc:
            tb = traceback.format_exc()
            logger.error("Tier 1 winrt_powershell_toast exception:\n%s", tb)
            attempts.append({"backend": "winrt_powershell_toast", "ok": False, "detail": f"{exc}"})

        # Tier 2: Classic Windows System Tray Balloon
        try:
            ok2, detail2 = _tier2_tray_balloon(title=title, message=message)
            attempts.append({"backend": "system_tray_balloon", "ok": ok2, "detail": detail2})
            if ok2:
                logger.info("Notification delivered via fallback system_tray_balloon: %s", detail2)
                return {"ok": True, "backend": "system_tray_balloon", "attempts": attempts, "error": ""}
            logger.warning("Tier 2 system_tray_balloon failed: %s", detail2)
        except Exception as exc:
            tb = traceback.format_exc()
            logger.error("Tier 2 system_tray_balloon exception:\n%s", tb)
            attempts.append({"backend": "system_tray_balloon", "ok": False, "detail": f"{exc}"})

        # Tier 3: In-App Desktop Banner via SSE
        try:
            ok3, detail3 = _tier3_in_app_sse(
                title=title,
                message=message,
                action_label=action_label,
                action_url=action_url,
            )
            attempts.append({"backend": "in_app_sse", "ok": ok3, "detail": detail3})
            if ok3:
                logger.info("Notification delivered via fallback in_app_sse: %s", detail3)
                return {"ok": True, "backend": "in_app_sse", "attempts": attempts, "error": ""}
            logger.warning("Tier 3 in_app_sse failed: %s", detail3)
        except Exception as exc:
            tb = traceback.format_exc()
            logger.error("Tier 3 in_app_sse exception:\n%s", tb)
            attempts.append({"backend": "in_app_sse", "ok": False, "detail": f"{exc}"})

        err_summary = " | ".join(f"{a['backend']}: {a['detail']}" for a in attempts if not a["ok"])
        logger.error("All notification backends failed: %s", err_summary)
        return {"ok": False, "backend": "none", "attempts": attempts, "error": err_summary}
    finally:
        if com_inited:
            try:
                ctypes.windll.ole32.CoUninitialize()
            except Exception:
                pass


def send_windows_toast(
    title: str,
    message: str,
    app_name: str = APP_NAME,
    launch_url: str = "",
    action_label: str = "",
    action_url: str = "",
    play_sound: bool = True,
    force: bool = False,
    also_ntfy: bool = True,
    wait_result: bool = False,
) -> bool | dict[str, Any]:
    """
    Fire a Windows notification through the 3-tier fallback chain paired with our
    decoupled custom Upwork WAV chime (`winsound`).
      - When `wait_result=False` (default for background scans): non-blocking thread, returns bool.
      - When `wait_result=True` (used by Test Notification): synchronous, returns full diagnostic dict.
    """
    if also_ntfy and not force:
        try:
            send_ntfy_push(
                title=title,
                message=message,
                click_url=action_url if action_url.startswith("http") else "",
                action_label=action_label if action_url.startswith("http") else "",
                action_url=action_url if action_url.startswith("http") else "",
            )
        except Exception:
            pass

    cfg = load_config()

    # Sound is completely decoupled so toast errors never silence the chime
    sound_played = False
    if play_sound:
        sound_played = play_notification_sound(force=force)

    if sys.platform != "win32":
        if wait_result:
            return {
                "ok": False,
                "backend": "unsupported_os",
                "sound_played": sound_played,
                "attempts": [],
                "error": f"Windows notifications require win32 (current: {sys.platform})",
            }
        return False

    if not force and not cfg.windows_notifications_enabled:
        if wait_result:
            return {
                "ok": False,
                "backend": "disabled",
                "sound_played": sound_played,
                "attempts": [],
                "error": "Windows notifications are disabled in Settings.",
            }
        return False

    if wait_result:
        res = _dispatch_3tier_sync(
            title=title or app_name,
            message=message,
            launch_url=launch_url,
            action_label=action_label,
            action_url=action_url,
        )
        res["sound_played"] = sound_played
        return res

    threading.Thread(
        target=_dispatch_3tier_sync,
        kwargs={
            "title": title or app_name,
            "message": message,
            "launch_url": launch_url,
            "action_label": action_label,
            "action_url": action_url,
        },
        name="win-toast-3tier",
        daemon=True,
    ).start()
    return True


def format_job_toast_content(job: dict[str, Any]) -> tuple[str, str]:
    """Build Upwork-style toast title & body for a single passing job."""
    budget = str(job.get("budget_text") or "").strip() or "Budget N/A"
    title = f"New Matching Job • {budget}"

    job_title = str(job.get("title") or "Upwork Job").strip()
    country = str(job.get("country") or "Unknown").strip()
    connects = job.get("connects_required")
    connects_part = f" • {connects} Connects" if connects is not None else ""

    warnings = job.get("all_warnings") or (
        list(job.get("local_warnings") or []) + list(job.get("ai_warnings") or [])
    )
    warn_count = len(warnings)
    warn_part = (
        f" • {warn_count} warning{'s' if warn_count != 1 else ''}"
        if warn_count > 0
        else ""
    )

    body = f"{job_title} - {country}{connects_part}{warn_part}"
    return title, body


def notify_new_matching_jobs(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Send native Windows toast notification(s) for newly passing Stage 3 jobs.
    Batching Guard:
      - 1..3 jobs: individual toast per job with 'Open Apply Page' button + click-to-focus.
      - >3 jobs (e.g. 5-hour backfill): single clean summary toast ('N New Matching Jobs Found').
    """
    if not jobs:
        return {"sent": 0, "batched": False}

    if len(jobs) > 3:
        top_titles = [str(j.get("title") or "Job")[:48] for j in jobs[:2]]
        extra = len(jobs) - len(top_titles)
        body = " • ".join(top_titles) + (f" (+{extra} more in Job Feed)" if extra > 0 else "")
        focus_url = build_focus_protocol_url(tab="feed")
        ok = bool(
            send_windows_toast(
                title=f"{len(jobs)} New Matching Jobs Found",
                message=body,
                launch_url=focus_url,
                action_label="Open Job Feed",
                action_url=focus_url,
                play_sound=True,
            )
        )
        return {"sent": 1 if ok else 0, "batched": True, "count": len(jobs)}

    sent_count = 0
    for idx, job in enumerate(jobs):
        toast_title, toast_body = format_job_toast_content(job)
        job_id = str(job.get("job_id") or "")
        apply_url = str(job.get("apply_url") or "")
        ok = bool(
            send_windows_toast(
                title=toast_title,
                message=toast_body,
                launch_url=build_focus_protocol_url(job_id=job_id, tab="feed"),
                action_label="Open Apply Page" if apply_url else "",
                action_url=apply_url,
                play_sound=(idx == 0),
            )
        )
        if ok:
            sent_count += 1
    return {"sent": sent_count, "batched": False, "count": len(jobs)}


def notify_rescued_job_ready(job: dict[str, Any]) -> bool:
    """Fire Windows toast + Upwork chime + ntfy.sh mobile push when a rescued job finishes Gemini Stage 3."""
    budget = str(job.get("budget_text") or "").strip() or "Budget N/A"
    toast_title = f"Rescued Job Ready • {budget}"
    _, toast_body = format_job_toast_content(job)
    job_id = str(job.get("job_id") or "")
    apply_url = str(job.get("apply_url") or "")
    return bool(
        send_windows_toast(
            title=toast_title,
            message=toast_body,
            launch_url=build_focus_protocol_url(job_id=job_id, tab="feed"),
            action_label="Open Apply Page" if apply_url else "",
            action_url=apply_url,
            play_sound=True,
            also_ntfy=True,
        )
    )


def send_test_windows_notification() -> dict[str, Any]:
    """
    Synchronous test preview returning exact backend used, all fallback attempt details,
    icon/wav diagnostics, and real error message if any backend failed.
    """
    sample_job = {
        "job_id": "2199000000000000001",
        "title": "YouTube Documentary Video Editor (Ongoing)",
        "budget_text": "Fixed $120",
        "country": "United Kingdom",
        "connects_required": 16,
        "all_warnings": ["Sample warning preview"],
        "apply_url": "https://www.upwork.com/nx/find-work/best-matches",
    }
    toast_title, toast_body = format_job_toast_content(sample_job)
    res = send_windows_toast(
        title=toast_title,
        message=toast_body,
        launch_url=build_focus_protocol_url(tab="feed"),
        action_label="Open Apply Page",
        action_url=sample_job["apply_url"],
        play_sound=True,
        force=True,
        also_ntfy=False,
        wait_result=True,
    )
    assert isinstance(res, dict)
    icon_p = get_persistent_notify_icon("png")
    return {
        "ok": bool(res.get("ok")),
        "backend": str(res.get("backend") or "none"),
        "title": toast_title,
        "message": toast_body,
        "sound_played": bool(res.get("sound_played")),
        "wav_exists": get_notify_wav_path().is_file(),
        "icon_path": str(icon_p) if icon_p else "",
        "log_path": str(get_notifications_log_path()),
        "attempts": res.get("attempts") or [],
        "error": str(res.get("error") or ""),
    }
