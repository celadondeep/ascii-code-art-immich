"""Live colored ASCII Christmas Tree animation with instant capture & Immich upload.

Examples:
    python main.py                        # Live interactive window (press F for fullscreen)
    python main.py --terminal             # Live 24-bit TrueColor ASCII in terminal
    python main.py --theme frost          # Start with Midnight Frost palette
    python main.py --record --upload      # Export seamless MP4 loop & upload to Immich
    python main.py --snapshot --upload    # Capture crisp PNG & upload to Immich
    python main.py --test-immich          # Verify Immich URL & API key from .env
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import threading
import time
import tkinter as tk

import cv2
import numpy as np
from PIL import Image, ImageTk

from christmas_tree import ChristmasTreeScene, THEMES
from immich_uploader import get_immich_config, test_immich_connection, upload_asset_to_immich
from renderer import AsciiGlyphRenderer, run_terminal_live


OUTPUT_DIR = Path(__file__).resolve().parent / "output"
WINDOW_NAME = "ASCII Christmas Tree · Live Code Art"


def _build_engine(
    width: int,
    height: int,
    cols: int,
    loop_seconds: float,
    theme: str,
    bloom: float,
) -> tuple[AsciiGlyphRenderer, ChristmasTreeScene]:
    renderer = AsciiGlyphRenderer(
        ramp=ChristmasTreeScene().ramp,
        width=width,
        height=height,
        cols=cols,
        bloom_strength=bloom,
    )
    scene = ChristmasTreeScene(
        cols=renderer.cols,
        rows=renderer.rows,
        loop_seconds=loop_seconds,
        theme=theme,
        char_aspect=renderer.char_aspect,
    )
    return renderer, scene


def _timestamp_tag(theme: str) -> str:
    return f"christmas_tree_{theme}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"


def save_snapshot(
    renderer: AsciiGlyphRenderer,
    scene: ChristmasTreeScene,
    t: float,
    out_path: Path | None = None,
) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    target = out_path or (OUTPUT_DIR / f"{_timestamp_tag(scene.theme_key)}.png")
    char_idx, rgb = scene.render_frame(t)
    frame_rgb = renderer.rasterize_rgb(char_idx, rgb)
    frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
    cv2.imwrite(str(target), frame_bgr)
    return target


def record_loop_mp4(
    width: int,
    height: int,
    cols: int,
    fps: int,
    duration: float,
    theme: str,
    bloom: float,
    out_path: Path | None = None,
) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    target = out_path or (OUTPUT_DIR / f"{_timestamp_tag(theme)}.mp4")

    renderer, scene = _build_engine(
        width=width,
        height=height,
        cols=cols,
        loop_seconds=duration,
        theme=theme,
        bloom=bloom,
    )

    total_frames = max(1, int(round(duration * fps)))
    # Try H.264 (avc1) first for widest Immich/browser compatibility, fallback to mp4v.
    writer = None
    for codec in ("avc1", "mp4v"):
        fourcc = cv2.VideoWriter_fourcc(*codec)
        candidate = cv2.VideoWriter(str(target), fourcc, float(fps), (width, height))
        if candidate.isOpened():
            writer = candidate
            break
        candidate.release()

    if writer is None:
        raise RuntimeError("Nepavyko atidaryti OpenCV MP4 įrašymo (avc1/mp4v).")

    t_start = time.perf_counter()
    print(f"Įrašoma {total_frames} kadrų ({width}x{height} @ {fps} fps, tema: {theme})...")
    try:
        for i in range(total_frames):
            t_frame = (i / float(total_frames)) * duration
            char_idx, rgb = scene.render_frame(t_frame)
            frame_rgb = renderer.rasterize_rgb(char_idx, rgb)
            frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
            writer.write(frame_bgr)
            if (i + 1) % max(1, fps * 2) == 0 or (i + 1) == total_frames:
                pct = (i + 1) * 100.0 / total_frames
                print(f"  Progresas: {pct:5.1f}% ({i + 1}/{total_frames})")
    finally:
        writer.release()

    elapsed = time.perf_counter() - t_start
    print(f"Išsaugota: {target} ({elapsed:.1f}s)")
    return target


def _try_upload(path: Path, args: argparse.Namespace) -> None:
    try:
        cfg = get_immich_config(
            url_override=args.immich_url,
            api_key_override=args.immich_key,
            album_id_override=args.album_id,
        )
        print(f"Keliama į Immich ({cfg.base_url})...")
        res = upload_asset_to_immich(path, cfg)
        status = res.get("status", "ok")
        asset_id = res.get("id", "?")
        album_note = f", albumas={res['addedToAlbum']}" if "addedToAlbum" in res else ""
        print(f"Immich įkėlimas baigtas: status={status}, id={asset_id}{album_note}")
    except Exception as exc:
        print(f"[Immich klaida] {exc}")


def run_live_window(args: argparse.Namespace) -> None:
    """Open a real-time interactive full-screen capable Tkinter window drawing the ASCII tree live."""
    prev_w, prev_h = args.preview_width, args.preview_height
    renderer, scene = _build_engine(
        width=prev_w,
        height=prev_h,
        cols=args.cols,
        loop_seconds=args.duration,
        theme=args.theme,
        bloom=args.bloom,
    )

    root = tk.Tk()
    root.title(WINDOW_NAME)
    root.configure(bg="#04060c")
    root.resizable(True, True)

    # Center window nicely on the user's screen.
    scr_w = root.winfo_screenwidth()
    scr_h = root.winfo_screenheight()
    win_w = min(prev_w, max(420, scr_w - 80))
    win_h = min(prev_h, max(640, scr_h - 100))
    pos_x = max(0, (scr_w - win_w) // 2)
    pos_y = max(0, (scr_h - win_h) // 2)
    root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")

    canvas_label = tk.Label(root, bg="#04060c", bd=0, highlightthickness=0)
    canvas_label.pack(fill=tk.BOTH, expand=True)

    state = {
        "fullscreen": bool(args.fullscreen),
        "paused": False,
        "sim_t": 0.0,
        "last_t": time.perf_counter(),
        "busy": False,
        "photo": None,
        "running": True,
        "renderer": renderer,
        "scene": scene,
        "cur_w": prev_w,
        "cur_h": prev_h,
    }

    if state["fullscreen"]:
        root.attributes("-fullscreen", True)

    print(
        "\n=== Gyva ASCII Kalėdų eglutė (5 etapų pasipuošimo animacija) ===\n"
        "  0/Bksp - Kartoti pasipuošimą nuo pradžių (snaigės -> eglė -> girlianda -> žaisliukai -> žvaigždė)\n"
        "  F      - Pilnas ekranas / langas\n"
        "  Space  - Pauzė / tęsti\n"
        "  1/2/3  - Temos (1: Classic Emerald, 2: Midnight Frost, 3: Warm Hearth)\n"
        "  S      - Išsaugoti PNG nuotrauką (output/)\n"
        "  R      - Įrašyti 24 s sklandžią MP4 istoriją (output/)\n"
        "  U      - Užfiksuoti PNG ir iškart įkelti į Immich\n"
        "  V      - Įrašyti MP4 istoriją ir iškart įkelti į Immich\n"
        "  Q/Esc  - Išeiti\n",
        flush=True,
    )

    def _rebuild_for_size(new_w: int, new_h: int) -> None:
        if new_w < 160 or new_h < 160:
            return
        if abs(new_w - state["cur_w"]) < 24 and abs(new_h - state["cur_h"]) < 24:
            return
        cur_theme = state["scene"].theme_key
        # Scale ASCII column density smoothly when going fullscreen / widescreen.
        scaled_cols = max(args.cols, int(round(args.cols * (new_w / float(max(1, prev_w))) * 0.85)))
        scaled_cols = min(scaled_cols, 180)
        new_r, new_s = _build_engine(
            width=new_w,
            height=new_h,
            cols=scaled_cols,
            loop_seconds=args.duration,
            theme=cur_theme,
            bloom=args.bloom,
        )
        state["renderer"] = new_r
        state["scene"] = new_s
        state["cur_w"] = new_w
        state["cur_h"] = new_h

    def _run_export_worker(kind: str, upload: bool) -> None:
        if state["busy"]:
            return
        state["busy"] = True
        theme_key = state["scene"].theme_key
        snap_t = state["sim_t"]
        root.title(f"{WINDOW_NAME} · {'Keliama į Immich' if upload else 'Išsaugoma'}...")

        def _worker() -> None:
            try:
                if kind == "png":
                    exp_r, exp_s = _build_engine(
                        width=args.width,
                        height=args.height,
                        cols=args.cols,
                        loop_seconds=args.duration,
                        theme=theme_key,
                        bloom=args.bloom,
                    )
                    saved = save_snapshot(exp_r, exp_s, snap_t)
                    print(f"Nuotrauka išsaugota: {saved}", flush=True)
                else:
                    saved = record_loop_mp4(
                        width=args.width,
                        height=args.height,
                        cols=args.cols,
                        fps=args.fps,
                        duration=args.duration,
                        theme=theme_key,
                        bloom=args.bloom,
                    )
                if upload:
                    _try_upload(saved, args)
            except Exception as exc:
                print(f"[Klaida] {exc}", flush=True)
            finally:
                state["busy"] = False
                if state["running"]:
                    root.after(0, lambda: root.title(WINDOW_NAME))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_key(event: tk.Event) -> None:
        ks = (event.keysym or "").lower()
        if ks in ("q", "escape"):
            if ks == "escape" and state["fullscreen"]:
                state["fullscreen"] = False
                root.attributes("-fullscreen", False)
            else:
                state["running"] = False
                root.destroy()
        elif ks in ("0", "backspace"):
            state["sim_t"] = 0.0
            state["last_t"] = time.perf_counter()
            print("Kartojama nuo pradžių...", flush=True)
        elif ks == "space":
            state["paused"] = not state["paused"]
        elif ks == "f":
            state["fullscreen"] = not state["fullscreen"]
            root.attributes("-fullscreen", state["fullscreen"])
        elif ks == "1":
            state["scene"].set_theme("classic")
            print(f"Tema: {THEMES['classic'].name}", flush=True)
        elif ks == "2":
            state["scene"].set_theme("frost")
            print(f"Tema: {THEMES['frost'].name}", flush=True)
        elif ks == "3":
            state["scene"].set_theme("hearth")
            print(f"Tema: {THEMES['hearth'].name}", flush=True)
        elif ks == "s":
            _run_export_worker("png", upload=False)
        elif ks == "u":
            _run_export_worker("png", upload=True)
        elif ks == "r":
            _run_export_worker("mp4", upload=False)
        elif ks == "v":
            _run_export_worker("mp4", upload=True)

    def _on_close() -> None:
        state["running"] = False
        root.destroy()

    root.bind("<KeyPress>", _on_key)
    root.protocol("WM_DELETE_WINDOW", _on_close)

    target_ms = max(10, int(round(1000.0 / max(1, args.fps))))

    def _tick() -> None:
        if not state["running"]:
            return
        now = time.perf_counter()
        if not state["paused"]:
            state["sim_t"] += now - state["last_t"]
        state["last_t"] = now

        # Match live render canvas to actual window size (handles fullscreen smoothly).
        cur_w = canvas_label.winfo_width()
        cur_h = canvas_label.winfo_height()
        if cur_w > 160 and cur_h > 160:
            _rebuild_for_size(cur_w, cur_h)

        char_idx, rgb = state["scene"].render_frame(state["sim_t"])
        frame_rgb = state["renderer"].rasterize_rgb(char_idx, rgb)
        photo = ImageTk.PhotoImage(Image.fromarray(frame_rgb))
        state["photo"] = photo
        canvas_label.configure(image=photo)

        elapsed_ms = int(round((time.perf_counter() - now) * 1000.0))
        delay = max(1, target_ms - elapsed_ms)
        root.after(delay, _tick)

    root.after(10, _tick)
    root.mainloop()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gyvai piešiama spalvota 3D ASCII Kalėdų eglutė (leo.code.art stiliumi) + įkėlimas į Immich."
    )
    parser.add_argument("--terminal", action="store_true", help="Rodyti gyvai 24-bit spalvotame terminale.")
    parser.add_argument("--fullscreen", action="store_true", help="Paleisti gyvą langą iškart per visą ekraną.")
    parser.add_argument("--theme", choices=list(THEMES.keys()), default="classic", help="Spalvų tema.")
    parser.add_argument("--cols", type=int, default=112, help="ASCII stulpelių tankis (didesnis = detalesnis).")
    parser.add_argument("--fps", type=int, default=30, help="Kadrų per sekundę skaičius.")
    parser.add_argument("--duration", type=float, default=24.0, help="Pilnos 5 etapų pasipuošimo kilpos trukmė sekundėmis.")
    parser.add_argument("--bloom", type=float, default=0.45, help="Švytėjimo (bloom) stiprumas (0.0..1.0).")

    parser.add_argument("--preview-width", type=int, default=640, help="Gyvo peržiūros lango plotis.")
    parser.add_argument("--preview-height", type=int, default=1024, help="Gyvo peržiūros lango aukštis.")
    parser.add_argument("--width", type=int, default=1080, help="Eksportuojamo PNG/MP4 plotis.")
    parser.add_argument("--height", type=int, default=1920, help="Eksportuojamo PNG/MP4 aukštis.")

    parser.add_argument("--record", action="store_true", help="Įrašyti sklandžią MP4 kilpą (be lango).")
    parser.add_argument("--snapshot", action="store_true", help="Išsaugoti vieną PNG kadrą (be lango).")
    parser.add_argument("--time", type=float, default=0.0, help="Kadro laikas sekundėmis (--snapshot režime).")
    parser.add_argument("--output", type=Path, default=None, help="Pasirinktinis išvesties failo kelias.")

    parser.add_argument("--upload", action="store_true", help="Automatiškai įkelti sugeneruotą failą į Immich.")
    parser.add_argument("--test-immich", action="store_true", help="Patikrinti ryšį su Immich serveriu.")
    parser.add_argument("--immich-url", type=str, default=None, help="Immich serverio URL (pvz. http://192.168.1.10:2283).")
    parser.add_argument("--immich-key", type=str, default=None, help="Immich API raktas.")
    parser.add_argument("--album-id", type=str, default=None, help="Pasirinktinis Immich albumo ID.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.test_immich:
        cfg = get_immich_config(args.immich_url, args.immich_key, args.album_id)
        me = test_immich_connection(cfg)
        print(f"Immich prisijungimas sėkmingas! Paskyra: {me.get('name') or me.get('email')} ({cfg.base_url})")
        return

    if args.terminal:
        run_terminal_live(theme=args.theme, fps=min(args.fps, 24), loop_seconds=args.duration)
        return

    if args.snapshot:
        renderer, scene = _build_engine(
            width=args.width,
            height=args.height,
            cols=args.cols,
            loop_seconds=args.duration,
            theme=args.theme,
            bloom=args.bloom,
        )
        saved = save_snapshot(renderer, scene, args.time, out_path=args.output)
        print(f"PNG išsaugotas: {saved}")
        if args.upload:
            _try_upload(saved, args)
        return

    if args.record:
        saved = record_loop_mp4(
            width=args.width,
            height=args.height,
            cols=args.cols,
            fps=args.fps,
            duration=args.duration,
            theme=args.theme,
            bloom=args.bloom,
            out_path=args.output,
        )
        if args.upload:
            _try_upload(saved, args)
        return

    run_live_window(args)


if __name__ == "__main__":
    main()
