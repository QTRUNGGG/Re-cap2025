#!/usr/bin/env python3
"""Render all photo segments in bright modern 2026 Liquid Glass & Daylight Editorial aesthetic:
- Zero dark vignettes, zero grids, zero dark camcorder boxes, zero lines
- Bright pastel studio Bento backdrops (Act 1), warm ivory Polaroid spreads (Act 2), sunlit pearl diptychs (Act 3)
- Bright airy iOS-style frosted blur backdrops for landscape photos with people/screenshots
- Clean frosted white Liquid Glass date pill (e.g. "Mar 01") in Poppins-SemiBold
- Fast -preset veryfast CRF 17 encoding piped directly to ffmpeg
"""
import concurrent.futures
import json
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TIMELINE_PATH = ROOT / "work" / "timeline.json"
SEG_DIR = ROOT / "work" / "segments"

W, H = 1080, 1920
FPS = 30
MONTH_TITLE = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

FONT_POPPINS_SEMI = str(ROOT / "assets" / "fonts" / "Poppins-SemiBold.ttf")
FONT_POPPINS_MED = str(ROOT / "assets" / "fonts" / "Poppins-Medium.ttf")

_FONT_CACHE = {}


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size)
    return _FONT_CACHE[key]


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_out_quart(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 4


def ease_in_out_sine(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return -(math.cos(math.pi * x) - 1.0) / 2.0


def format_date_short(month: int, orig_date_label: str) -> str:
    """Turn '01.03' or '03.12.25' + month into sleek 'Mar 01'."""
    m_lbl = MONTH_TITLE[month] if 1 <= month <= 12 else "2026"
    day = ""
    if orig_date_label and "." in orig_date_label:
        day = orig_date_label.split(".")[0].strip()
    if day and day.isdigit():
        return f"{m_lbl} {day.zfill(2)}"
    return m_lbl


def load_rgb(path: str) -> np.ndarray:
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    if bgr is None:
        raise RuntimeError(f"Failed to read image: {path}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def cover_crop(img: np.ndarray, tw: int, th: int, bias_y: float = 0.40) -> np.ndarray:
    ih, iw = img.shape[:2]
    scale = max(tw / iw, th / ih)
    nw = max(tw, int(round(iw * scale)))
    nh = max(th, int(round(ih * scale)))
    resized = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC)
    x0 = (nw - tw) // 2
    y0 = max(0, min(nh - th, int(round((nh - th) * bias_y))))
    return resized[y0 : y0 + th, x0 : x0 + tw]


def fit_inside(img: np.ndarray, max_w: int, max_h: int) -> np.ndarray:
    ih, iw = img.shape[:2]
    scale = min(max_w / iw, max_h / ih)
    nw = max(2, int(round(iw * scale)))
    nh = max(2, int(round(ih * scale)))
    return cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC)


def make_rounded_mask(w: int, h: int, radius: int) -> np.ndarray:
    m = Image.new("L", (w * 2, h * 2), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=radius * 2, fill=255)
    m = m.resize((w, h), Image.Resampling.LANCZOS)
    return (np.asarray(m, dtype=np.float32) / 255.0)[..., None]


def make_soft_pastel_canvas(base_rgb: tuple[int, int, int], orb1: tuple[int, int, int], orb2: tuple[int, int, int]) -> np.ndarray:
    """Create bright, clean luminous pastel mesh backdrop with zero lines or grids."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xn = xx / W
    yn = yy / H
    d1 = np.exp(-(((xn - 0.18) ** 2 + ((yn - 0.16) * 1.45) ** 2) / 0.28))
    d2 = np.exp(-(((xn - 0.84) ** 2 + ((yn - 0.82) * 1.45) ** 2) / 0.30))
    canvas = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        val = base_rgb[c] * (1.0 - 0.38 * d1 - 0.38 * d2) + orb1[c] * 0.38 * d1 + orb2[c] * 0.38 * d2
        canvas[..., c] = val
    return np.clip(canvas, 0, 255).astype(np.uint8)


# Precompute bright studio canvases once per Act (zero lines/grids!)
BG_ACT1 = make_soft_pastel_canvas((248, 249, 253), (255, 198, 174), (178, 218, 255))
BG_ACT2 = make_soft_pastel_canvas((252, 249, 244), (253, 224, 152), (178, 240, 232))
BG_ACT3 = make_soft_pastel_canvas((254, 250, 244), (255, 214, 180), (244, 220, 238))


def make_bright_frosted_backdrop(img: np.ndarray, act: int) -> np.ndarray:
    """Airy iOS 26 Liquid Glass bright frosted blur backdrop (NEVER dark/muddy)."""
    bg = cover_crop(img, W, H, bias_y=0.5)
    small = cv2.resize(bg, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), sigmaX=18, sigmaY=18)
    bg = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    # Mix gently toward luminous white/pearl so landscape cards float in soft daylight
    veil = np.array([250.0, 251.0, 255.0], dtype=np.float32) if act == 1 else (
        np.array([253.0, 250.0, 245.0], dtype=np.float32) if act == 2 else np.array([254.0, 249.0, 242.0], dtype=np.float32)
    )
    out = bg * 0.62 + veil * 0.38
    return np.clip(out, 0, 255).astype(np.uint8)


# Precompute whisper-fine organic grain bank for Act 3 (bright warm glow, NOT harsh dirty noise)
_GRNG = np.random.default_rng(20261226)
GRAIN_BANK = []
for _ in range(10):
    _g = _GRNG.normal(0.0, 2.0, (H // 2, W // 2)).astype(np.float32)
    GRAIN_BANK.append(cv2.resize(_g, (W, H), interpolation=cv2.INTER_NEAREST)[..., None])


def grade_frame(rgb: np.ndarray, act: int, frame_idx: int, seed: int) -> np.ndarray:
    """Bright, fresh modern color grading — ZERO dark vignettes."""
    f = rgb.astype(np.float32)
    if act == 1:
        # Fresh vivid daylight pop
        f = (f - 128.0) * 1.05 + 133.0
        gray = f.mean(axis=2, keepdims=True)
        f = gray + (f - gray) * 1.08
    elif act == 2:
        # Clean airy natural daylight
        f = (f - 128.0) * 1.02 + 132.0
        gray = f.mean(axis=2, keepdims=True)
        f = gray + (f - gray) * 1.03
        f[..., 0] += 3.0
        f[..., 1] += 1.0
    else:
        # Sunlit golden-hour warmth + whisper-fine organic grain (bright, never brown/muddy!)
        f = (f - 128.0) * 1.01 + 134.0
        f[..., 0] += 6.0
        f[..., 1] += 2.5
        f[..., 2] -= 2.5
        f += GRAIN_BANK[(seed * 7 + frame_idx) % len(GRAIN_BANK)]
    return np.clip(f, 0, 255).astype(np.uint8)


def make_glass_date_pill(month: int, orig_date_label: str) -> np.ndarray:
    """Sleek frosted white Liquid Glass date pill (e.g. 'Mar 01') — zero dark scrim, zero red dot."""
    label = format_date_short(month, orig_date_label)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    d = ImageDraw.Draw(ov)

    font = get_font(FONT_POPPINS_SEMI, 28)
    tb = d.textbbox((0, 0), label, font=font)
    tw = tb[2] - tb[0]
    th = tb[3] - tb[1]
    px, py = 72, 148
    pw = tw + 52
    ph = 54

    # Soft diffused daylight shadow under pill
    ds.rounded_rectangle((px, py + 6, px + pw, py + ph + 6), radius=27, fill=(15, 23, 42, 34))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=9))
    ov = Image.alpha_composite(sh, ov)
    d = ImageDraw.Draw(ov)

    # Frosted Liquid Glass capsule + specular bright white edge
    d.rounded_rectangle(
        (px, py, px + pw, py + ph),
        radius=27,
        fill=(255, 255, 255, 206),
        outline=(255, 255, 255, 245),
        width=2,
    )
    tx = px + (pw - tw) // 2 - tb[0]
    ty = py + (ph - th) // 2 - tb[1]
    d.text((tx, ty), label, font=font, fill=(17, 24, 39, 250))
    return np.asarray(ov, dtype=np.uint8)


def composite_rgba(dst: np.ndarray, rgba: np.ndarray, alpha_mul: float = 1.0) -> np.ndarray:
    if alpha_mul <= 0.001:
        return dst
    a = (rgba[..., 3:4].astype(np.float32) / 255.0) * alpha_mul
    return np.clip(dst.astype(np.float32) * (1.0 - a) + rgba[..., :3].astype(np.float32) * a, 0, 255).astype(np.uint8)


def paste_glass_card(
    canvas: np.ndarray,
    card_rgb: np.ndarray,
    mask: np.ndarray,
    cx: float,
    cy: float,
    scale: float = 1.0,
    opacity: float = 1.0,
    shadow: bool = True,
    rim_px: int = 4,
):
    """Paste rounded photo card centered at (cx, cy) with soft daylight shadow and clean white specular rim."""
    if opacity <= 0.01 or scale <= 0.05:
        return
    ch, cw = card_rgb.shape[:2]
    nw = max(2, int(round(cw * scale)))
    nh = max(2, int(round(ch * scale)))
    c_res = cv2.resize(card_rgb, (nw, nh), interpolation=cv2.INTER_LINEAR) if (nw != cw or nh != ch) else card_rgb
    m_res = cv2.resize(mask[..., 0], (nw, nh), interpolation=cv2.INTER_LINEAR)[..., None] if (nw != cw or nh != ch) else mask

    x0 = int(round(cx - nw / 2))
    y0 = int(round(cy - nh / 2))

    # Soft diffused daylight shadow (subtle slate tint, NOT heavy black!)
    if shadow:
        sy0 = y0 + 18
        sx0 = x0
        dx0, dy0 = max(0, sx0), max(0, sy0)
        dx1, dy1 = min(W, sx0 + nw), min(H, sy0 + nh)
        if dx1 > dx0 and dy1 > dy0:
            sm = m_res[dy0 - sy0 : dy1 - sy0, dx0 - sx0 : dx1 - sx0] * (0.14 * opacity)
            canvas[dy0:dy1, dx0:dx1] = (canvas[dy0:dy1, dx0:dx1].astype(np.float32) * (1.0 - sm) + np.array([15, 23, 42], dtype=np.float32) * sm).astype(np.uint8)

    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(W, x0 + nw), min(H, y0 + nh)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    src = c_res[dy0 - y0 : dy1 - y0, dx0 - x0 : dx1 - x0].astype(np.float32)
    alpha = m_res[dy0 - y0 : dy1 - y0, dx0 - x0 : dx1 - x0] * opacity
    roi = canvas[dy0:dy1, dx0:dx1].astype(np.float32)
    canvas[dy0:dy1, dx0:dx1] = np.clip(roi * (1.0 - alpha) + src * alpha, 0, 255).astype(np.uint8)

    # Crisp specular white glass edge (modern iOS 26 feel)
    if rim_px > 0 and opacity > 0.25:
        ov = Image.new("RGBA", (dx1 - dx0, dy1 - dy0), (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        rad = max(2, int(round(30 * scale)))
        dr.rounded_rectangle(
            (0 - (dx0 - x0), 0 - (dy0 - y0), nw - 1 - (dx0 - x0), nh - 1 - (dy0 - y0)),
            radius=rad,
            outline=(255, 255, 255, int(225 * opacity)),
            width=rim_px,
        )
        canvas[dy0:dy1, dx0:dx1] = composite_rgba(canvas[dy0:dy1, dx0:dx1], np.asarray(ov, dtype=np.uint8), 1.0)


def open_ffmpeg_writer(out_path: Path, n_frames: int) -> subprocess.Popen:
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-frames:v", str(n_frames),
        str(out_path),
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def render_single(seg: dict, idx: int, out_path: Path):
    it = seg["items"][0]
    act = seg["act"]
    dur = float(seg["duration"])
    n_frames = max(1, int(round(dur * FPS)))
    img = load_rgb(it["norm_path"])
    framing = it["framing"]
    direction = 1 if idx % 2 == 0 else -1
    hud = make_glass_date_pill(seg["month"], it.get("orig_date_label", ""))

    proc = open_ffmpeg_writer(out_path, n_frames)
    try:
        if framing == "portrait_bleed":
            base = cover_crop(img, int(W * 1.12), int(H * 1.12), bias_y=0.40)
            bh, bw = base.shape[:2]
            for f in range(n_frames):
                p = f / max(1, n_frames - 1)
                pe = ease_in_out_sine(p) if act >= 2 else ease_out_cubic(p)
                zoom = (1.0 + 0.08 * pe) if direction > 0 else (1.08 - 0.08 * pe)
                cw = int(round(W * 1.12 / zoom))
                ch = int(round(H * 1.12 / zoom))
                cx = bw * 0.5 + (pe - 0.5) * 14 * direction
                cy = bh * 0.48 + (pe - 0.5) * 16 * (-direction)
                x0 = int(max(0, min(bw - cw, round(cx - cw * 0.5))))
                y0 = int(max(0, min(bh - ch, round(cy - ch * 0.5))))
                crop = cv2.resize(base[y0 : y0 + ch, x0 : x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
                frame = grade_frame(crop, act, f, idx)
                frame = composite_rgba(frame, hud, min(1.0, (f + 1) / 4.0))
                proc.stdin.write(frame.tobytes())

        elif framing == "framed_blur":
            bg = make_bright_frosted_backdrop(img, act)
            fg = fit_inside(img, 964, 1180)
            fh, fw = fg.shape[:2]
            mask = make_rounded_mask(fw, fh, 30)
            for f in range(n_frames):
                p = f / max(1, n_frames - 1)
                pe = ease_in_out_sine(p) if act >= 2 else ease_out_quart(p)
                canvas = bg.copy()
                sc = (0.94 + 0.06 * ease_out_cubic(min(1.0, p / 0.28))) if act == 1 else (0.985 + 0.032 * pe)
                paste_glass_card(canvas, fg, mask, W * 0.5, H * 0.5 + 10, scale=sc, opacity=1.0, shadow=True, rim_px=4)
                frame = grade_frame(canvas, act, f, idx)
                frame = composite_rgba(frame, hud, min(1.0, (f + 1) / 4.0))
                proc.stdin.write(frame.tobytes())

        else:  # pan_bleed
            ih, iw = img.shape[:2]
            sc_h = H / ih
            nw = max(W, int(round(iw * sc_h)))
            scaled = cv2.resize(img, (nw, H), interpolation=cv2.INTER_AREA if sc_h < 1.0 else cv2.INTER_CUBIC)
            extra = nw - W
            if extra < 40:
                base = cover_crop(img, int(W * 1.10), int(H * 1.10), bias_y=0.5)
                bh, bw = base.shape[:2]
                for f in range(n_frames):
                    p = ease_in_out_sine(f / max(1, n_frames - 1))
                    zoom = 1.0 + 0.07 * p
                    cw, ch = int(round(W * 1.10 / zoom)), int(round(H * 1.10 / zoom))
                    x0 = max(0, min(bw - cw, (bw - cw) // 2))
                    y0 = max(0, min(bh - ch, (bh - ch) // 2))
                    crop = cv2.resize(base[y0 : y0 + ch, x0 : x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
                    frame = grade_frame(crop, act, f, idx)
                    frame = composite_rgba(frame, hud, min(1.0, (f + 1) / 4.0))
                    proc.stdin.write(frame.tobytes())
            else:
                span = min(extra, int(extra * 0.85))
                start_x = (extra - span) * 0.5
                for f in range(n_frames):
                    p = ease_in_out_sine(f / max(1, n_frames - 1)) if act >= 2 else (f / max(1, n_frames - 1))
                    x0 = int(round(start_x + (span * p if direction > 0 else span * (1.0 - p))))
                    x0 = max(0, min(extra, x0))
                    crop = scaled[:, x0 : x0 + W]
                    frame = grade_frame(crop, act, f, idx)
                    frame = composite_rgba(frame, hud, min(1.0, (f + 1) / 4.0))
                    proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed on {seg['id']}")


def bento_slots(n: int) -> list[tuple[int, int, int, int]]:
    x0, y0 = 62, 248
    gw, gh = 956, 1380
    gap = 20
    if n == 2:
        th = (gh - gap) // 2
        return [(x0, y0, gw, th), (x0, y0 + th + gap, gw, th)]
    if n == 3:
        top_h = 740
        bot_h = gh - top_h - gap
        bw = (gw - gap) // 2
        return [(x0, y0, gw, top_h), (x0, y0 + top_h + gap, bw, bot_h), (x0 + bw + gap, y0 + top_h + gap, bw, bot_h)]
    cw = (gw - gap) // 2
    ch = (gh - gap) // 2
    return [
        (x0, y0, cw, ch),
        (x0 + cw + gap, y0, cw, ch),
        (x0, y0 + ch + gap, cw, ch),
        (x0 + cw + gap, y0 + ch + gap, cw, ch),
    ]


def render_bento(seg: dict, idx: int, out_path: Path):
    items = seg["items"]
    n = len(items)
    act = seg["act"]
    dur = float(seg["duration"])
    n_frames = max(1, int(round(dur * FPS)))
    reveals = seg.get("tile_reveal_times", [i * 0.28 for i in range(n)])
    slots = bento_slots(n)

    prepared = []
    for it, (sx, sy, sw, sh) in zip(items, slots):
        img = load_rgb(it["norm_path"])
        tile = cover_crop(img, int(sw * 1.08), int(sh * 1.08), bias_y=0.38)
        mask = make_rounded_mask(sw, sh, 30)
        prepared.append((tile, mask, sx, sy, sw, sh))

    hud = make_glass_date_pill(seg["month"], items[0].get("orig_date_label", ""))
    proc = open_ffmpeg_writer(out_path, n_frames)
    try:
        for f in range(n_frames):
            t = f / FPS
            canvas = BG_ACT1.copy()
            for ti, (tile, mask, sx, sy, sw, sh) in enumerate(prepared):
                rt = reveals[ti]
                if t < rt:
                    continue
                lt = t - rt
                pe = ease_out_quart(min(1.0, lt / 0.22))
                zoom = 1.0 + 0.055 * min(1.0, lt / max(0.3, dur - rt))
                th, tw = tile.shape[:2]
                cw = int(round(sw * 1.08 / zoom))
                ch = int(round(sh * 1.08 / zoom))
                x0 = max(0, min(tw - cw, (tw - cw) // 2))
                y0 = max(0, min(th - ch, (th - ch) // 2))
                crop = cv2.resize(tile[y0 : y0 + ch, x0 : x0 + cw], (sw, sh), interpolation=cv2.INTER_LINEAR)
                sc = 0.90 + 0.10 * pe
                lift = (1.0 - pe) * 26.0
                paste_glass_card(canvas, crop, mask, sx + sw * 0.5, sy + sh * 0.5 + lift, scale=sc, opacity=pe, shadow=True, rim_px=4)
            frame = grade_frame(canvas, act, f, idx)
            frame = composite_rgba(frame, hud, 1.0)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed on {seg['id']}")


def render_flash(seg: dict, idx: int, out_path: Path):
    items = seg["items"]
    n = len(items)
    act = seg["act"]
    per = float(seg.get("per_photo_dur", 0.34))
    dur = float(seg["duration"])
    n_frames = max(1, int(round(dur * FPS)))

    prepared = []
    for it in items:
        img = load_rgb(it["norm_path"])
        if it["framing"] == "framed_blur":
            bg = make_bright_frosted_backdrop(img, act)
            fg = fit_inside(img, 964, 1180)
            mask = make_rounded_mask(fg.shape[1], fg.shape[0], 28)
            paste_glass_card(bg, fg, mask, W * 0.5, H * 0.5, scale=1.0, opacity=1.0, shadow=True, rim_px=4)
            base = cv2.resize(bg, (int(W * 1.09), int(H * 1.09)), interpolation=cv2.INTER_LINEAR)
        else:
            base = cover_crop(img, int(W * 1.09), int(H * 1.09), bias_y=0.38)
        hud = make_glass_date_pill(seg["month"], it.get("orig_date_label", ""))
        prepared.append((base, hud))

    proc = open_ffmpeg_writer(out_path, n_frames)
    try:
        for f in range(n_frames):
            t = f / FPS
            ci = min(n - 1, int(t / per))
            lt = t - ci * per
            base, hud = prepared[ci]
            pe = ease_out_cubic(min(1.0, lt / 0.14))
            zoom = 1.08 - 0.08 * pe
            bh, bw = base.shape[:2]
            cw = int(round(W * 1.09 / zoom))
            ch = int(round(H * 1.09 / zoom))
            x0, y0 = (bw - cw) // 2, (bh - ch) // 2
            crop = cv2.resize(base[y0 : y0 + ch, x0 : x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
            if lt < 0.035:
                crop = np.clip(crop.astype(np.float32) + 26.0, 0, 255).astype(np.uint8)
            frame = grade_frame(crop, act, f, idx)
            frame = composite_rgba(frame, hud, 1.0)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed on {seg['id']}")


def make_polaroid_card(img: np.ndarray, card_w: int, card_h: int, date_short: str, angle_deg: float) -> np.ndarray:
    """Clean modern white Polaroid print with soft daylight shadow and Poppins-Medium date."""
    pad = 20
    bot = 74
    inner_w = card_w - pad * 2
    inner_h = card_h - pad - bot
    photo = cover_crop(img, inner_w, inner_h, bias_y=0.38)

    margin = 40
    base = Image.new("RGBA", (card_w + margin * 2, card_h + margin * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    ds.rounded_rectangle((margin, margin + 12, margin + card_w, margin + card_h + 12), radius=10, fill=(15, 23, 42, 46))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=14))
    base = Image.alpha_composite(base, sh)

    card = Image.new("RGBA", (card_w, card_h), (255, 255, 255, 255))
    # Slightly rounded inner photo corner for refined 2026 look
    pmask = Image.new("L", (inner_w * 2, inner_h * 2), 0)
    ImageDraw.Draw(pmask).rounded_rectangle((0, 0, inner_w * 2 - 1, inner_h * 2 - 1), radius=14, fill=255)
    pmask = pmask.resize((inner_w, inner_h), Image.Resampling.LANCZOS)
    card.paste(Image.fromarray(photo), (pad, pad), pmask)

    dr = ImageDraw.Draw(card)
    font = get_font(FONT_POPPINS_MED, 24)
    tb = dr.textbbox((0, 0), date_short, font=font)
    dr.text((pad + 4, card_h - bot + 22 - tb[1]), date_short, font=font, fill=(71, 85, 105, 240))

    base.alpha_composite(card, (margin, margin))
    rot = base.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(0, 0, 0, 0))
    return np.asarray(rot, dtype=np.uint8)


def render_spread(seg: dict, idx: int, out_path: Path):
    """Act 2 bright warm ivory Polaroid spread (ZERO gridlines!)."""
    items = seg["items"]
    n = len(items)
    act = seg["act"]
    dur = float(seg["duration"])
    n_frames = max(1, int(round(dur * FPS)))
    reveals = seg.get("tile_reveal_times", [i * 0.44 for i in range(n)])

    if n == 2:
        # Staggered with zero date-label overlap!
        specs = [
            (610, 720, W * 0.40, 585, -3.2),
            (610, 720, W * 0.60, 1275, 2.8),
        ]
    else:
        specs = [
            (515, 595, W * 0.34, 520, -3.5),
            (515, 595, W * 0.66, 940, 3.0),
            (515, 595, W * 0.35, 1385, -2.0),
        ]

    cards = []
    for it, (cw, ch, cx, cy, ang) in zip(items, specs):
        img = load_rgb(it["norm_path"])
        lbl = format_date_short(seg["month"], it.get("orig_date_label", ""))
        rgba = make_polaroid_card(img, cw, ch, lbl, ang)
        cards.append((rgba, cx, cy))

    hud = make_glass_date_pill(seg["month"], items[0].get("orig_date_label", ""))
    proc = open_ffmpeg_writer(out_path, n_frames)
    try:
        for f in range(n_frames):
            t = f / FPS
            canvas = BG_ACT2.copy()
            for ci, (rgba, cx, cy) in enumerate(cards):
                rt = reveals[ci]
                if t < rt:
                    continue
                lt = t - rt
                pe = ease_out_cubic(min(1.0, lt / 0.34))
                drift = math.sin(t * 0.8 + ci * 1.4) * 5.0
                rh, rw = rgba.shape[:2]
                sc = 0.90 + 0.10 * pe
                nw, nh = max(2, int(round(rw * sc))), max(2, int(round(rh * sc)))
                r_res = cv2.resize(rgba, (nw, nh), interpolation=cv2.INTER_LINEAR)
                y_cur = cy + (1.0 - pe) * 50.0 + drift
                x0 = int(round(cx - nw * 0.5))
                y0 = int(round(y_cur - nh * 0.5))
                dx0, dy0 = max(0, x0), max(0, y0)
                dx1, dy1 = min(W, x0 + nw), min(H, y0 + nh)
                if dx1 > dx0 and dy1 > dy0:
                    sub = r_res[dy0 - y0 : dy1 - y0, dx0 - x0 : dx1 - x0]
                    canvas[dy0:dy1, dx0:dx1] = composite_rgba(canvas[dy0:dy1, dx0:dx1], sub, pe)
            frame = grade_frame(canvas, act, f, idx)
            frame = composite_rgba(frame, hud, 1.0)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed on {seg['id']}")


def render_diptych(seg: dict, idx: int, out_path: Path):
    """Act 3 sunlit warm pearl diptych (ZERO dark background, ZERO lines!)."""
    items = seg["items"]
    act = seg["act"]
    dur = float(seg["duration"])
    n_frames = max(1, int(round(dur * FPS)))
    reveals = seg.get("tile_reveal_times", [0.0, 0.55])

    tw, th = 910, 640
    slots = [(W * 0.5, 610), (W * 0.5, 1300)]
    mask = make_rounded_mask(tw, th, 30)
    prep = [cover_crop(load_rgb(it["norm_path"]), int(tw * 1.08), int(th * 1.08), bias_y=0.38) for it in items]

    hud = make_glass_date_pill(seg["month"], items[0].get("orig_date_label", ""))
    proc = open_ffmpeg_writer(out_path, n_frames)
    try:
        for f in range(n_frames):
            t = f / FPS
            canvas = BG_ACT3.copy()
            for ti, (tile, (cx, cy)) in enumerate(zip(prep, slots)):
                rt = reveals[ti]
                if t < rt:
                    continue
                lt = t - rt
                pe = ease_out_cubic(min(1.0, lt / 0.55))
                zoom = 1.0 + 0.055 * ease_in_out_sine(min(1.0, lt / max(0.5, dur - rt)))
                th0, tw0 = tile.shape[:2]
                cw, ch = int(round(tw * 1.08 / zoom)), int(round(th * 1.08 / zoom))
                x0, y0 = (tw0 - cw) // 2, (th0 - ch) // 2
                crop = cv2.resize(tile[y0 : y0 + ch, x0 : x0 + cw], (tw, th), interpolation=cv2.INTER_LINEAR)
                paste_glass_card(canvas, crop, mask, cx, cy + (1.0 - pe) * 22.0, scale=0.96 + 0.04 * pe, opacity=pe, shadow=True, rim_px=4)
            frame = grade_frame(canvas, act, f, idx)
            frame = composite_rgba(frame, hud, 1.0)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed on {seg['id']}")


def render_one_job(args: tuple[int, dict]) -> str:
    idx, seg = args
    out_path = SEG_DIR / f"{seg['id']}.mp4"
    t = seg["type"]
    if t == "photo_single":
        render_single(seg, idx, out_path)
    elif t == "photo_bento":
        render_bento(seg, idx, out_path)
    elif t == "photo_flash":
        render_flash(seg, idx, out_path)
    elif t == "photo_spread":
        render_spread(seg, idx, out_path)
    elif t == "photo_diptych":
        render_diptych(seg, idx, out_path)
    else:
        raise ValueError(f"Unknown photo segment type: {t}")
    return seg["id"]


def main():
    SEG_DIR.mkdir(parents=True, exist_ok=True)
    tl = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
    all_jobs = [(i, s) for i, s in enumerate(tl["segments"]) if s["type"].startswith("photo_")]
    jobs = [(i, s) for i, s in all_jobs if not (SEG_DIR / f"{s['id']}.mp4").exists()]
    skipped = len(all_jobs) - len(jobs)
    print(f"Rendering {len(jobs)} bright 2026 photo segments ({skipped} cached) @ 1080x1920 30fps...", flush=True)
    if not jobs:
        print("ALL PHOTO SEGMENTS RENDERED!")
        return
    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(render_one_job, j) for j in jobs]
        for fut in concurrent.futures.as_completed(futs):
            sid = fut.result()
            done += 1
            if done % 15 == 0 or done == len(jobs):
                print(f"  [{done}/{len(jobs)}] photo segments rendered (last: {sid})", flush=True)
    print("ALL PHOTO SEGMENTS RENDERED!")


if __name__ == "__main__":
    main()
