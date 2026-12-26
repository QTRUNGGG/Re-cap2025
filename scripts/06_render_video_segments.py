#!/usr/bin/env python3
"""Render all 13 MP4 video highlights in bright modern 2026 Liquid Glass style:
- 100% muted (-an)
- Bright frosted Liquid Glass backdrop for landscape clips with people (no dark dimming)
- Clean bright daylight/golden-hour color grading (no dark vignette)
- Sleek frosted white date pill (e.g. 'Jan 23') using Poppins-SemiBold
"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMELINE_PATH = ROOT / "work" / "timeline.json"
SEG_DIR = ROOT / "work" / "segments"

FONT_POPPINS_SEMI = str(ROOT / "assets" / "fonts" / "Poppins-SemiBold.ttf")
MONTH_TITLE = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def format_date_short(month: int, orig_date_label: str) -> str:
    m_lbl = MONTH_TITLE[month] if 1 <= month <= 12 else "2026"
    day = ""
    if orig_date_label and "." in orig_date_label:
        day = orig_date_label.split(".")[0].strip()
    if day and day.isdigit():
        return f"{m_lbl} {day.zfill(2)}"
    return m_lbl


def escape_drawtext(s: str) -> str:
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")


def render_video_seg(seg: dict):
    it = seg["items"][0]
    raw_path = it["raw_path"]
    out_path = SEG_DIR / f"{seg['id']}.mp4"
    start = float(it["trim_start"])
    dur = float(it["trim_dur"])
    act = seg["act"]
    framing = it["framing"]
    label = escape_drawtext(format_date_short(seg["month"], it.get("orig_date_label", "")))

    # Bright modern color grading — ZERO dark vignettes!
    if act == 1:
        grade = "eq=contrast=1.05:saturation=1.08:brightness=0.025"
        grain = ""
    elif act == 2:
        grade = "eq=contrast=1.02:saturation=1.03:brightness=0.02,colorbalance=rs=0.015:gs=0.005:bs=-0.01"
        grain = ""
    else:
        grade = "eq=contrast=1.01:saturation=0.98:brightness=0.025,colorbalance=rs=0.028:gs=0.012:bs=-0.015"
        grain = ",noise=alls=2:allf=t"

    # Sleek frosted light Liquid Glass date tag (drawbox + Poppins-SemiBold dark ink — zero red dot!)
    hud = (
        f",drawbox=x=72:y=148:w=166:h=50:color=0xFFFFFF@0.80:t=fill"
        f",drawbox=x=72:y=148:w=166:h=50:color=0xFFFFFF@0.96:t=2"
        f",drawtext=fontfile='{FONT_POPPINS_SEMI}':text='{label}':x=72+(166-text_w)/2:y=148+(50-text_h)/2:fontsize=27:fontcolor=0x111827@0.96"
    )

    if framing == "portrait_bleed":
        fc = (
            f"[0:v]fps=30,scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,{grade}{grain}{hud},setsar=1,format=yuv420p[vout]"
        )
    elif framing == "framed_blur":
        # Bright luminous frosted blur (lifted with white pearl veil — NEVER gloomy/dark!)
        fc = (
            f"[0:v]fps=30,split[bg][fg];"
            f"[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=32,"
            f"lutrgb=r='val*0.62+96':g='val*0.62+96':b='val*0.62+98'[bg2];"
            f"[fg]scale=964:-2:force_original_aspect_ratio=decrease,pad=iw+12:ih+12:6:6:color=0xFFFFFF@0.92[fg2];"
            f"[bg2][fg2]overlay=(W-w)/2:(H-h)/2,{grade}{grain}{hud},setsar=1,format=yuv420p[vout]"
        )
    else:  # pan_bleed
        fc = (
            f"[0:v]fps=30,scale=-2:1920,"
            f"crop=1080:1920:'max(0,min(iw-1080,(iw-1080)*t/{max(0.5, dur):.3f}))':0,"
            f"{grade}{grain}{hud},setsar=1,format=yuv420p[vout]"
        )

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", f"{start:.3f}",
        "-t", f"{dur:.3f}",
        "-i", raw_path,
        "-an",
        "-filter_complex", fc,
        "-map", "[vout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        "-r", "30", "-movflags", "+faststart",
        str(out_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg video clip failed on {seg['id']} ({raw_path}): {res.stderr}")
    print(f"  -> {seg['id']} ({it['name']}, {framing}, act={act}, dur={dur:.2f}s)", flush=True)


def main():
    SEG_DIR.mkdir(parents=True, exist_ok=True)
    tl = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
    vsegs = [s for s in tl["segments"] if s["type"] == "video_clip"]
    print(f"Rendering {len(vsegs)} bright 2026 video highlights (100% muted, 1080x1920 @ 30fps)...", flush=True)
    for s in vsegs:
        render_video_seg(s)
    print("ALL VIDEO SEGMENTS RENDERED!")


if __name__ == "__main__":
    main()
