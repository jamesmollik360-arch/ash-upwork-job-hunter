"""
Native Upwork-Style Windows 10/11 Toast Notifications & Bundled WAV Sound Engine.

Features:
  - Uses `winotify` with App ID `Ash Upwork Job Hunter`, bundled `assets/app_icon.png`,
    silent Windows toast audio (`<audio silent="true" />`), click-to-focus protocol
    (`ashupwork://focus?job_id=...`), and direct `"Open Apply Page"` action button.
  - Plays custom bundled `assets/upwork_notify.wav` via Python's built-in `winsound`
    (`SND_FILENAME | SND_ASYNC`) so the Upwork-style dual-tone chime fires reliably
    even when PyWebView is minimized or hidden in the system tray.
  - Smart Batching Guard: >3 new jobs in a single scan (e.g., 5-hour backfill) are
    grouped into one clean summary toast instead of spamming Windows Action Center.
"""
from __future__ import annotations

import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

from backend.config_manager import load_config
from backend.paths import get_icon_ico_path, get_icon_png_path, get_notify_wav_path
from version import APP_NAME

try:
    import winsound
except ImportError:
    winsound = None  # type: ignore[assignment]

try:
    from winotify import Notification, audio as winotify_audio
except ImportError:
    Notification = None  # type: ignore[assignment]
    winotify_audio = None  # type: ignore[assignment]

FOCUS_PROTOCOL_SCHEME = "ashupwork"


def _xml_safe(text: str, max_len: int = 240) -> str:
    cleaned = (text or "").replace("\r", " ").replace("\n", " ").strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "…"
    # Escape XML entities & single quotes (since winotify embeds XML inside PowerShell @"..."@ / strings)
    return xml_escape(cleaned, {'"': "&quot;", "'": "&apos;"})


def _xml_safe_url(url: str) -> str:
    return xml_escape((url or "").strip(), {'"': "&quot;", "'": "&apos;"})


def build_focus_protocol_url(job_id: str = "", tab: str = "feed") -> str:
    if job_id:
        return f"{FOCUS_PROTOCOL_SCHEME}://focus?job_id={quote(str(job_id))}&tab={quote(tab)}"
    return f"{FOCUS_PROTOCOL_SCHEME}://focus?tab={quote(tab)}"


def register_focus_protocol() -> bool:
    """
    Register per-user HKCU\\Software\\Classes\\ashupwork URL protocol (zero admin rights)
    so clicking a Windows toast brings Ash Upwork Job Hunter straight to the foreground
    on the target job without opening a browser tab.
    """
    if sys.platform != "win32":
        return False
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

        ico = get_icon_ico_path()
        if ico.exists():
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{base}\DefaultIcon") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{ico}",0')

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{base}\shell\open\command") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, cmd)
        return True
    except Exception:
        return False


def play_notification_sound(force: bool = False) -> bool:
    """Play bundled assets/upwork_notify.wav asynchronously via built-in winsound."""
    if sys.platform != "win32" or winsound is None:
        return False
    if not force:
        try:
            if not load_config().sound_enabled:
                return False
        except Exception:
            pass

    wav_path = get_notify_wav_path()
    if not wav_path.exists():
        return False
    try:
        winsound.PlaySound(
            str(wav_path),
            winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
        )
        return True
    except Exception:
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
    """
    Send an optional lightweight mobile push alert via ntfy.sh so the user's Android
    phone rings even when the Android companion app is closed.
    """
    topic = sanitize_ntfy_topic(force_topic or load_config().ntfy_topic)
    if not topic:
        return False

    endpoint = f"https://ntfy.sh/{quote(topic, safe='')}"
    # ASCII-safe HTTP header for Title (ntfy supports UTF-8 body)
    ascii_title = (title or APP_NAME).replace("•", "-").encode("ascii", "ignore").decode("ascii").strip() or APP_NAME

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
        message="YouTube Documentary Video Editor — United Kingdom • 16 Connects (Test push from Ash Upwork Job Hunter)",
        action_label="Open Apply Page",
        action_url="https://www.upwork.com/nx/find-work/best-matches",
        priority="high",
        force_topic=topic,
    )
    return {"ok": ok, "topic": topic, "message": f"Sent test push to ntfy.sh/{topic}."}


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
) -> bool:
    """
    Fire a non-blocking native Windows 10/11 toast via `winotify` (silent system audio)
    paired with our custom bundled `assets/upwork_notify.wav` via `winsound`.
    Optionally mirrors to `ntfy.sh` for mobile push alerts when configured.
    """
    if also_ntfy and not force:
        send_ntfy_push(
            title=title,
            message=message,
            click_url=action_url if action_url.startswith("http") else "",
            action_label=action_label if action_url.startswith("http") else "",
            action_url=action_url if action_url.startswith("http") else "",
        )

    if sys.platform != "win32":
        return False

    cfg = load_config()
    if not force and not cfg.windows_notifications_enabled:
        # Even if popups are off, honor sound if explicitly enabled for proposal/job alerts
        if play_sound and cfg.sound_enabled:
            play_notification_sound(force=False)
        return False

    if play_sound:
        play_notification_sound(force=force)

    if Notification is None:
        return False

    icon_path = get_icon_png_path()
    icon_str = str(icon_path.resolve()) if icon_path.exists() else ""
    safe_title = _xml_safe(title or app_name, max_len=120)
    safe_msg = _xml_safe(message or "", max_len=260)
    safe_launch = _xml_safe_url(launch_url or build_focus_protocol_url())

    def _dispatch() -> None:
        try:
            toast = Notification(
                app_id=app_name,
                title=safe_title,
                msg=safe_msg,
                icon=icon_str,
                duration="short",
                launch=safe_launch,
            )
            # Explicitly mute Windows default ding so only our custom upwork_notify.wav plays
            if winotify_audio is not None:
                toast.audio = winotify_audio.Silent
            if action_label and action_url:
                toast.add_actions(
                    label=_xml_safe(action_label, max_len=40),
                    launch=_xml_safe_url(action_url),
                )
            toast.show()
        except Exception:
            pass

    threading.Thread(target=_dispatch, name="win-toast", daemon=True).start()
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
        f" • ⚠️ {warn_count} warning{'s' if warn_count != 1 else ''}"
        if warn_count > 0
        else ""
    )

    body = f"{job_title} — {country}{connects_part}{warn_part}"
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
        ok = send_windows_toast(
            title=f"{len(jobs)} New Matching Jobs Found",
            message=body,
            launch_url=focus_url,
            action_label="Open Job Feed",
            action_url=focus_url,
            play_sound=True,
        )
        return {"sent": 1 if ok else 0, "batched": True, "count": len(jobs)}

    sent_count = 0
    for idx, job in enumerate(jobs):
        toast_title, toast_body = format_job_toast_content(job)
        job_id = str(job.get("job_id") or "")
        apply_url = str(job.get("apply_url") or "")
        ok = send_windows_toast(
            title=toast_title,
            message=toast_body,
            launch_url=build_focus_protocol_url(job_id=job_id, tab="feed"),
            action_label="Open Apply Page" if apply_url else "",
            action_url=apply_url,
            # Play sound once per batch so 2-3 rapid toasts don't stack audio
            play_sound=(idx == 0),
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
    return send_windows_toast(
        title=toast_title,
        message=toast_body,
        launch_url=build_focus_protocol_url(job_id=job_id, tab="feed"),
        action_label="Open Apply Page" if apply_url else "",
        action_url=apply_url,
        play_sound=True,
        also_ntfy=True,
    )


def send_test_windows_notification() -> dict[str, Any]:
    """Preview the native Windows toast popup + Upwork-style WAV chime from Settings."""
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
    ok = send_windows_toast(
        title=toast_title,
        message=toast_body,
        launch_url=build_focus_protocol_url(tab="feed"),
        action_label="Open Apply Page",
        action_url=sample_job["apply_url"],
        play_sound=True,
        force=True,
    )
    return {
        "ok": ok,
        "title": toast_title,
        "message": toast_body,
        "wav_exists": get_notify_wav_path().exists(),
    }
