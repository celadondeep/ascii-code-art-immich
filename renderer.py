"""Fast NumPy glyph-atlas renderer and 24-bit ANSI TrueColor terminal renderer.

Converts (char_idx, rgb) ASCII grids into razor-sharp anti-aliased frames at 50+ FPS
with subtle optical bloom, or streams live TrueColor ANSI frames directly to a terminal.
"""

from __future__ import annotations

import os
import sys
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from christmas_tree import ChristmasTreeScene


DEFAULT_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\CascadiaMono.ttf",
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\lucon.ttf",
    r"C:\Windows\Fonts\cour.ttf",
)


def _load_monospace_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in DEFAULT_FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, font_size)
            except OSError:
                continue
    return ImageFont.load_default()


class AsciiGlyphRenderer:
    """Vectorized rasterizer that turns an ASCII character grid + RGB array into a crisp image."""

    def __init__(
        self,
        ramp: str,
        width: int = 1080,
        height: int = 1920,
        cols: int = 112,
        bg_rgb: tuple[int, int, int] = (4, 6, 12),
        bloom_strength: float = 0.42,
    ) -> None:
        self.ramp = ramp
        self.target_w = int(width)
        self.target_h = int(height)
        self.bg_rgb = np.array(bg_rgb, dtype=np.float32)
        self.bloom_strength = float(bloom_strength)

        # Compute crisp integer cell dimensions to fit target_w x target_h cleanly.
        self.cell_w = max(6, self.target_w // cols)
        self.cols = self.target_w // self.cell_w
        # Typical monospace aspect ratio ~1.72 gives elegant vertical density like leo.code.art.
        self.cell_h = max(10, int(round(self.cell_w * 1.65)))
        self.rows = self.target_h // self.cell_h

        self.grid_w = self.cols * self.cell_w
        self.grid_h = self.rows * self.cell_h
        self.pad_x = (self.target_w - self.grid_w) // 2
        self.pad_y = (self.target_h - self.grid_h) // 2
        self.char_aspect = float(self.cell_w) / float(self.cell_h)

        # Build pre-rasterized alpha mask atlas: shape (len(ramp), cell_h, cell_w) in [0, 1].
        font_size = max(8, int(round(self.cell_h * 0.92)))
        font = _load_monospace_font(font_size)
        atlas = np.zeros((len(ramp), self.cell_h, self.cell_w), dtype=np.float32)

        for idx, ch in enumerate(ramp):
            if ch == " ":
                continue
            img = Image.new("L", (self.cell_w, self.cell_h), 0)
            draw = ImageDraw.Draw(img)
            bbox = draw.textbbox((0, 0), ch, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            ox = (self.cell_w - tw) / 2.0 - bbox[0]
            oy = (self.cell_h - th) / 2.0 - bbox[1]
            draw.text((ox, oy), ch, fill=255, font=font)
            atlas[idx] = np.asarray(img, dtype=np.float32) / 255.0

        self.atlas = atlas

    def rasterize_rgb(self, char_idx: np.ndarray, rgb: np.ndarray) -> np.ndarray:
        """Render (rows, cols) char_idx + rgb into a (target_h, target_w, 3) uint8 RGB image."""
        # Lookup all glyph masks at once: (rows, cols, cell_h, cell_w)
        masks = self.atlas[char_idx][..., None]  # (rows, cols, cell_h, cell_w, 1)
        fg = rgb.astype(np.float32)[:, :, None, None, :]  # (rows, cols, 1, 1, 3)

        # Blend character foreground over subtle dark canvas.
        cells = self.bg_rgb + masks * (fg - self.bg_rgb)
        # Stitch grid into full frame: (rows, cell_h, cols, cell_w, 3) -> (grid_h, grid_w, 3)
        frame = cells.transpose(0, 2, 1, 3, 4).reshape(self.grid_h, self.grid_w, 3)

        # Subtle optical bloom around bright fairy lights, star, and highlights.
        if self.bloom_strength > 0.0:
            bright = np.clip(frame - 92.0, 0.0, 255.0)
            # Downsample for fast silky Gaussian halo.
            small = cv2.resize(
                bright,
                (max(1, self.grid_w // 4), max(1, self.grid_h // 4)),
                interpolation=cv2.INTER_AREA,
            )
            glow_small = cv2.GaussianBlur(small, (0, 0), sigmaX=6.5, sigmaY=6.5)
            glow = cv2.resize(glow_small, (self.grid_w, self.grid_h), interpolation=cv2.INTER_LINEAR)
            frame = np.clip(frame + glow * (self.bloom_strength * 1.25), 0.0, 255.0)

        frame_u8 = frame.astype(np.uint8)

        if self.grid_w == self.target_w and self.grid_h == self.target_h:
            return frame_u8

        canvas = np.empty((self.target_h, self.target_w, 3), dtype=np.uint8)
        canvas[:, :] = self.bg_rgb.astype(np.uint8)
        canvas[self.pad_y : self.pad_y + self.grid_h, self.pad_x : self.pad_x + self.grid_w] = frame_u8
        return canvas


def _enable_windows_ansi() -> None:
    """Enable Virtual Terminal Processing on Windows consoles so 24-bit color works."""
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        pass


def run_terminal_live(
    theme: str = "classic",
    fps: float = 20.0,
    loop_seconds: float = 24.0,
) -> None:
    """Play the colored ASCII Christmas tree live right inside the terminal (Ctrl+C to stop)."""
    _enable_windows_ansi()
    try:
        term_size = os.get_terminal_size()
        cols = max(48, term_size.columns - 1)
        rows = max(24, term_size.lines - 2)
    except OSError:
        cols, rows = 96, 44

    scene = ChristmasTreeScene(
        cols=cols,
        rows=rows,
        loop_seconds=loop_seconds,
        theme=theme,
        char_aspect=0.50,
    )
    ramp = scene.ramp
    frame_interval = 1.0 / max(1.0, fps)
    start_t = time.perf_counter()

    # Hide cursor & clear screen.
    sys.stdout.write("\x1b[?25l\x1b[2J")
    sys.stdout.flush()
    try:
        while True:
            t0 = time.perf_counter()
            elapsed = t0 - start_t
            char_idx, rgb = scene.render_frame(elapsed)

            lines: list[str] = ["\x1b[H"]
            for r in range(rows):
                row_chars = char_idx[r]
                row_rgb = rgb[r]
                parts: list[str] = []
                last_rgb: tuple[int, int, int] | None = None
                for c in range(cols):
                    ch = ramp[int(row_chars[c])]
                    if ch == " ":
                        parts.append(" ")
                        continue
                    cur = (int(row_rgb[c, 0]), int(row_rgb[c, 1]), int(row_rgb[c, 2]))
                    if cur != last_rgb:
                        parts.append(f"\x1b[38;2;{cur[0]};{cur[1]};{cur[2]}m{ch}")
                        last_rgb = cur
                    else:
                        parts.append(ch)
                lines.append("".join(parts) + "\x1b[0m")

            sys.stdout.write("\n".join(lines))
            sys.stdout.flush()

            dt = time.perf_counter() - t0
            if dt < frame_interval:
                time.sleep(frame_interval - dt)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h\n")
        sys.stdout.flush()
