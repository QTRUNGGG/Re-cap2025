#!/usr/bin/env python3
"""Extract 12 representative preview frames across Intro, Act 1, Act 2, Act 3, Outro
and build 2 bright studio 2x3 contact sheets for visual QA and user approval.
"""
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
MP4 = ROOT / "out" / "recap-2026-9x16.mp4"
TL_PATH = ROOT / "work" / "timeline.json"
SYNC_PATH = ROOT / "work" / "sfx_events_synced.json"
PREV_DIR = ROOT / "out" / "previews"
ARTIFACT_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/f5634b6b-898e-40d6-a297-73d73e67eac6")

FONT_SEMI = str(ROOT / "assets" / "fonts" / "Poppins-SemiBold.ttf")
FONT_MED = str(ROOT / "assets" / "fonts" / "Poppins-Medium.ttf")


def extract_frame(t_sec: float, out_png: Path):
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-ss", f"{max(0.0, t_sec):.3f}",
            "-i", str(MP4),
            "-frames:v", "1",
            str(out_png),
        ],
        check=True,
    )


def pick_seg(segs, starts, pred):
    for s in segs:
        if pred(s):
            return s, starts.get(s["id"], 0.0)
    return None, 0.0


def build_contact_sheet(items: list[tuple[Path, str]], out_png: Path, title: str):
    """Bright clean studio contact sheet (#F4F5F7 canvas, #111827 Poppins labels)."""
    tw, th = 420, 746
    pad = 28
    header = 86
    label_h = 46
    cols, rows = 3, 2
    cw = pad + cols * (tw + pad)
    ch = header + rows * (th + label_h + pad) + pad
    sheet = Image.new("RGB", (cw, ch), (244, 245, 247))
    dr = ImageDraw.Draw(sheet)
    ft = ImageFont.truetype(FONT_SEMI, 28)
    fl = ImageFont.truetype(FONT_MED, 19)
    dr.text((pad, 26), title, font=ft, fill=(17, 24, 39))

    for i, (img_path, lbl) in enumerate(items[:6]):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = header + r * (th + label_h + pad)
        with Image.open(img_path) as im:
            thumb = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        # Subtle rounded corners for clean preview presentation
        mask = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), radius=18, fill=255)
        sheet.paste(thumb, (x, y), mask)
        dr.text((x + 6, y + th + 12), lbl, font=fl, fill=(55, 65, 81))

    sheet.save(out_png, "PNG", optimize=True)


def main():
    PREV_DIR.mkdir(parents=True, exist_ok=True)
    tl = json.loads(TL_PATH.read_text(encoding="utf-8"))
    sync = json.loads(SYNC_PATH.read_text(encoding="utf-8"))
    segs = tl["segments"]
    starts = sync["segment_starts"]

    picks = []

    def add_pick(label: str, pred, offset_frac: float = 0.55):
        s, gt = pick_seg(segs, starts, pred)
        if s is not None:
            t = gt + min(s["duration"] * offset_frac, max(0.3, s["duration"] - 0.15))
            picks.append((label, t, s["id"]))

    add_pick("01 Intro · 2026", lambda s: s["type"] == "card_intro", 0.58)
    add_pick("02 Act 1 · March card", lambda s: s["type"] == "card_month" and s["act"] == 1 and s["month"] >= 3, 0.58)
    add_pick("03 Act 1 · Bento burst", lambda s: s["type"] == "photo_bento" and len(s["items"]) >= 3, 0.85)
    add_pick("04 Act 1 · Framed people", lambda s: s["type"] == "photo_single" and s["act"] == 1 and s["items"][0]["framing"] == "framed_blur", 0.50)
    add_pick("05 Act 1 · Video clip", lambda s: s["type"] == "video_clip" and s["act"] == 1, 0.45)
    add_pick("06 Act 2 · May card", lambda s: s["type"] == "card_month" and s["act"] == 2, 0.58)

    add_pick("07 Act 2 · Polaroid spread", lambda s: s["type"] == "photo_spread", 0.82)
    add_pick("08 Act 2 · Scenic pan", lambda s: s["type"] == "photo_single" and s["act"] == 2 and s["items"][0]["framing"] == "pan_bleed", 0.50)
    add_pick("09 Act 3 · October card", lambda s: s["type"] == "card_month" and s["act"] == 3 and s["month"] >= 10, 0.58)
    add_pick("10 Act 3 · Portrait", lambda s: s["type"] == "photo_single" and s["act"] == 3 and s["items"][0]["framing"] == "portrait_bleed", 0.50)
    add_pick("11 Act 3 · Video clip", lambda s: s["type"] == "video_clip" and s["act"] == 3, 0.50)
    add_pick("12 Outro · Thank you", lambda s: s["type"] == "card_outro", 0.52)

    extracted = []
    for i, (lbl, t, sid) in enumerate(picks):
        out_p = PREV_DIR / f"v2_frame_{i+1:02d}.png"
        extract_frame(t, out_p)
        extracted.append((out_p, f"{lbl} ({t:.1f}s)"))
        print(f"  Extracted {out_p.name} @ {t:.2f}s [{sid}] -> {lbl}", flush=True)

    p1 = PREV_DIR / "preview_part1_high_energy.png"
    p2 = PREV_DIR / "preview_part2_warm_ending.png"
    build_contact_sheet(extracted[:6], p1, "2026 Recap Preview  ·  Part 1 (Intro, Act 1 & May)")
    build_contact_sheet(extracted[6:12], p2, "2026 Recap Preview  ·  Part 2 (Polaroid, Act 3 & Outro)")

    shutil.copy2(p1, ARTIFACT_DIR / p1.name)
    shutil.copy2(p2, ARTIFACT_DIR / p2.name)
    print(f"Saved bright v2 contact sheets to {PREV_DIR} and {ARTIFACT_DIR}!")


if __name__ == "__main__":
    main()
