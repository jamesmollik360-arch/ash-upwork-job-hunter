"""
Frameless rounded-corner (16px radius) native startup splash screen for Ash Upwork Job Hunter.

  - 760x440px centered on primary screen, transparent outer corners via 4x super-sampled Pillow mask
  - Crisp bundled Plus Jakarta Sans typography rendered with anti-aliasing in Pillow
  - High-contrast v1.1.0 badge (#14A800 solid fill + bold #FFFFFF text)
  - Left Panel (~45% width, solid dark #0F1110) + Right Panel (~55% width, full-bleed Upwork banner)
"""
from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from typing import Any, Callable, Optional

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

from backend.paths import get_assets_dir, get_icon_png_path, get_splash_banner_path
from version import APP_COPYRIGHT, APP_NAME, APP_SUBTITLE, APP_TAGLINE, APP_VERSION

CHROMA_KEY = "#010203"
CHROMA_RGB = (1, 2, 3)


def _load_splash_font(weight: int, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fonts_dir = get_assets_dir() / "fonts"
    candidates = [
        fonts_dir / f"PlusJakartaSans-{weight}.ttf",
        fonts_dir / "PlusJakartaSans-600.ttf",
        fonts_dir / "PlusJakartaSans-400.ttf",
        Path(r"C:\Windows\Fonts\SegUIVar.ttf"),
        Path(r"C:\Windows\Fonts\segoeuib.ttf" if weight >= 600 else r"C:\Windows\Fonts\segoeui.ttf"),
    ]
    for path in candidates:
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text_pixels(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        for word in words:
            trial = f"{cur} {word}".strip() if cur else word
            bbox = draw.textbbox((0, 0), trial, font=font)
            if (bbox[2] - bbox[0]) <= max_width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


def build_rounded_splash_card(
    width: int = 760,
    height: int = 440,
    left_w: int = 342,
    corner_radius: int = 16,
    logo_path: Optional[Path] = None,
    banner_path: Optional[Path] = None,
) -> Image.Image:
    """Compose the 760x440 splash card with 4x super-sampled 16px rounded corners
    and crisp bundled Plus Jakarta Sans typography.
    """
    right_w = width - left_w

    # 1. Left panel solid dark #0F1110 + dark fallback on right
    card = Image.new("RGBA", (width, height), (15, 17, 16, 255))
    right_fill = Image.new("RGBA", (right_w, height), (22, 26, 24, 255))
    card.paste(right_fill, (left_w, 0))

    # 2. Full-bleed splash banner clipped cleanly into right 55% panel
    if banner_path and banner_path.is_file():
        with Image.open(banner_path) as im_art:
            fitted = ImageOps.fit(
                im_art.convert("RGBA"),
                (right_w, height),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.45),
            )
            card.paste(fitted, (left_w, 0))

    draw = ImageDraw.Draw(card)

    # Subtle vertical separator between left dark panel and right banner
    draw.line([(left_w, 0), (left_w, height)], fill=(255, 255, 255, 28), width=1)

    # 3. Rounded dark container + composited Upwork icon top-left (x=28, y=30, 48x48)
    if logo_path and logo_path.is_file():
        with Image.open(logo_path) as im_logo:
            draw.rounded_rectangle(
                (28, 30, 78, 80),
                radius=11,
                fill=(24, 28, 25, 255),
                outline=(20, 168, 0, 105),
                width=1,
            )
            resized_logo = im_logo.convert("RGBA").resize((42, 42), Image.Resampling.LANCZOS)
            card.alpha_composite(resized_logo, (32, 34))
            draw = ImageDraw.Draw(card)

    # 4. Anti-aliased Plus Jakarta Sans Typography on Left Panel
    font_brand = _load_splash_font(700, 18)
    font_sub = _load_splash_font(700, 11)
    font_ver = _load_splash_font(700, 12)
    font_tagline = _load_splash_font(600, 14)
    font_body = _load_splash_font(400, 11)
    font_credits = _load_splash_font(400, 10)

    # Brand Name + BY JAMIL MOLLICK
    draw.text((90, 32), APP_NAME, font=font_brand, fill=(255, 255, 255, 255))
    draw.text((91, 57), APP_SUBTITLE, font=font_sub, fill=(20, 168, 0, 255))

    # High-Contrast Version Pill: solid #14A800 fill with bold #FFFFFF text
    ver_label = f"v{APP_VERSION}"
    vb = draw.textbbox((0, 0), ver_label, font=font_ver)
    vw = vb[2] - vb[0]
    vh = vb[3] - vb[1]
    pill_x0, pill_y0 = 28, 124
    pill_w = max(64, vw + 24)
    pill_h = 26
    draw.rounded_rectangle(
        (pill_x0, pill_y0, pill_x0 + pill_w, pill_y0 + pill_h),
        radius=13,
        fill=(20, 168, 0, 255),
    )
    draw.text(
        (pill_x0 + (pill_w - vw) // 2 - vb[0], pill_y0 + (pill_h - vh) // 2 - vb[1]),
        ver_label,
        font=font_ver,
        fill=(255, 255, 255, 255),
    )

    # Tagline
    y_cur = 166
    for line in _wrap_text_pixels(draw, APP_TAGLINE, font_tagline, 286):
        draw.text((28, y_cur), line, font=font_tagline, fill=(244, 247, 244, 255))
        y_cur += 21

    # Copyright
    y_copy = max(y_cur + 14, 218)
    for line in _wrap_text_pixels(draw, f"{APP_COPYRIGHT}\nAll rights reserved.", font_body, 286):
        draw.text((28, y_copy), line, font=font_body, fill=(155, 166, 155, 255))
        y_copy += 17

    # Subtle bottom engine credits
    credits_str = "Local $0 Filter Engine · Upwork MCP · Portfolio Router · Gemini Stage 3"
    y_cred = 388
    for line in _wrap_text_pixels(draw, credits_str, font_credits, 286):
        draw.text((28, y_cred), line, font=font_credits, fill=(108, 118, 108, 255))
        y_cred += 14

    # 5. 4x super-sampled 16px rounded-corner alpha mask
    ss = 4
    mask_hi = Image.new("L", (width * ss, height * ss), 0)
    ImageDraw.Draw(mask_hi).rounded_rectangle(
        [0, 0, width * ss - 1, height * ss - 1],
        radius=corner_radius * ss,
        fill=255,
    )
    rounded_mask = mask_hi.resize((width, height), Image.Resampling.LANCZOS)

    # 6. Subtle 1px outer border
    border_hi = Image.new("RGBA", (width * ss, height * ss), (0, 0, 0, 0))
    ImageDraw.Draw(border_hi).rounded_rectangle(
        [ss // 2, ss // 2, width * ss - 1 - ss // 2, height * ss - 1 - ss // 2],
        radius=corner_radius * ss,
        outline=(255, 255, 255, 38),
        width=ss,
    )
    border_layer = border_hi.resize((width, height), Image.Resampling.LANCZOS)
    card = Image.alpha_composite(card, border_layer)

    # 7. Composite onto chroma-key for clean transparent rounded outer corners
    key_bg = Image.new("RGBA", (width, height), (*CHROMA_RGB, 255))
    key_bg.paste(card, (0, 0), rounded_mask)
    return key_bg.convert("RGB")


class AppSplashScreen:
    """Frameless 760x440 rounded splash screen shown while FastAPI & SQLite boot."""

    WIDTH = 760
    HEIGHT = 440
    LEFT_W = 342
    CORNER_RADIUS = 16
    CHROMA_KEY = CHROMA_KEY

    def __init__(
        self,
        init_worker: Callable[[Callable[[str, int], None]], Any],
    ) -> None:
        self.init_worker = init_worker
        self.init_result: Any = None
        self.init_error: Optional[BaseException] = None
        self._closed = False
        self._current_status = "Initializing..."
        self._current_pct = 5

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.title(f"{APP_NAME} — Loading")
        self.root.configure(bg=self.CHROMA_KEY)
        try:
            self.root.attributes("-topmost", True)
        except Exception:
            pass
        try:
            self.root.wm_attributes("-transparentcolor", self.CHROMA_KEY)
        except Exception:
            pass

        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(0, (screen_w - self.WIDTH) // 2)
        y = max(0, (screen_h - self.HEIGHT) // 2)
        self.root.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

        logo_path = get_icon_png_path()
        banner_path = get_splash_banner_path()
        card_img = build_rounded_splash_card(
            width=self.WIDTH,
            height=self.HEIGHT,
            left_w=self.LEFT_W,
            corner_radius=self.CORNER_RADIUS,
            logo_path=logo_path if logo_path.is_file() else None,
            banner_path=banner_path if banner_path.is_file() else None,
        )
        self.card_photo = ImageTk.PhotoImage(card_img)

        self.canvas = tk.Canvas(
            self.root,
            width=self.WIDTH,
            height=self.HEIGHT,
            bg=self.CHROMA_KEY,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_image(0, 0, anchor="nw", image=self.card_photo)

        # Dynamic Status Label & Progress Bar (clean Segoe UI Variable Text)
        upwork_green = "#14A800"
        self._status_item = self.canvas.create_text(
            28,
            340,
            anchor="nw",
            text=self._current_status,
            font=("Segoe UI Variable Text", 9, "bold"),
            fill=upwork_green,
            width=286,
        )

        self._bar_x0 = 28
        self._bar_y0 = 366
        self._bar_y1 = 371
        self._bar_max_w = 286
        self.canvas.create_rectangle(
            self._bar_x0,
            self._bar_y0,
            self._bar_x0 + self._bar_max_w,
            self._bar_y1,
            fill="#1F2621",
            outline="",
        )
        self._progress_item = self.canvas.create_rectangle(
            self._bar_x0,
            self._bar_y0,
            self._bar_x0 + 18,
            self._bar_y1,
            fill=upwork_green,
            outline="",
        )

    def update_status(self, text: str, progress_pct: int) -> None:
        if self._closed:
            return
        pct = max(0, min(100, int(progress_pct)))
        self._current_status = text
        self._current_pct = pct
        self.canvas.itemconfig(self._status_item, text=text)
        new_x1 = self._bar_x0 + int(round(self._bar_max_w * (pct / 100.0)))
        self.canvas.coords(self._progress_item, self._bar_x0, self._bar_y0, new_x1, self._bar_y1)
        self.root.update_idletasks()

    def report_progress(self, text: str, progress_pct: int) -> None:
        if self._closed:
            return
        try:
            self.root.after(0, self.update_status, text, progress_pct)
        except Exception:
            pass

    def _run_background(self) -> None:
        try:
            self.init_result = self.init_worker(self.report_progress)
        except BaseException as exc:
            self.init_error = exc
        finally:
            try:
                self.root.after(180, self.finish)
            except Exception:
                pass

    def run(self) -> Any:
        threading.Thread(target=self._run_background, daemon=True, name="ash-splash-init").start()
        self.root.mainloop()
        if self.init_error is not None:
            raise self.init_error
        return self.init_result

    def finish(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.root.destroy()
        except Exception:
            pass
