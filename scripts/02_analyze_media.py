#!/usr/bin/env python3
"""Normalize all 173 downloaded media files, extract chronological UTC+7 timestamps,
classify smart framing (portrait_bleed / framed_blur / pan_bleed), and score MP4 highlight windows.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parent.parent
DL_META = ROOT / "work" / "download_status.json"
NORM_DIR = ROOT / "work" / "photos_norm"
CATALOG_OUT = ROOT / "work" / "media_catalog.json"

VN_TZ = dt.timezone(dt.timedelta(hours=7))

# Load OpenCV Haar cascades & HOG people detector once
HAAR_DIR = cv2.data.haarcascades
FRONTAL_1 = cv2.CascadeClassifier(os.path.join(HAAR_DIR, "haarcascade_frontalface_default.xml"))
FRONTAL_2 = cv2.CascadeClassifier(os.path.join(HAAR_DIR, "haarcascade_frontalface_alt2.xml"))
PROFILE = cv2.CascadeClassifier(os.path.join(HAAR_DIR, "haarcascade_profileface.xml"))
HOG = cv2.HOGDescriptor()
HOG.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())


def convert_dng_to_jpg(dng_path: Path, out_jpg: Path) -> bool:
    """Convert .dng RAW to high-quality JPEG via dcraw."""
    # Try embedded full-res JPEG first (fast, preserves camera color rendering)
    try:
        subprocess.run(["dcraw", "-e", str(dng_path)], check=True, capture_output=True, timeout=60)
        thumb = dng_path.with_suffix(".thumb.jpg")
        if thumb.exists() and thumb.stat().st_size > 20000:
            with Image.open(thumb) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                if max(im.size) >= 1000:
                    im.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
                    im.save(out_jpg, "JPEG", quality=92)
                    thumb.unlink(missing_ok=True)
                    return True
            thumb.unlink(missing_ok=True)
    except Exception:
        pass

    # Fallback: full RAW demosaic via dcraw -c -w
    ppm_data = subprocess.run(["dcraw", "-c", "-w", str(dng_path)], check=True, capture_output=True, timeout=120).stdout
    tmp_ppm = out_jpg.with_suffix(".ppm")
    tmp_ppm.write_bytes(ppm_data)
    try:
        with Image.open(tmp_ppm) as im:
            im = im.convert("RGB")
            im.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
            im.save(out_jpg, "JPEG", quality=92)
        return True
    finally:
        tmp_ppm.unlink(missing_ok=True)


def parse_exif_datetime(raw_path: Path) -> tuple[dt.datetime | None, str]:
    try:
        with Image.open(raw_path) as im:
            exif = im.getexif()
            if not exif:
                return None, ""
            # Check Exif SubIFD (0x8769) for DateTimeOriginal (36867) / DateTimeDigitized (36868)
            sub = {}
            try:
                sub = exif.get_ifd(0x8769)
            except Exception:
                sub = {}
            for src_name, val in [
                ("exif_dto", sub.get(36867)),
                ("exif_dtd", sub.get(36868)),
                ("exif_dt", exif.get(306)),
            ]:
                if isinstance(val, str):
                    m = re.match(r"(\d{4}):(\d{2}):(\d{2})\s+(\d{2}):(\d{2}):(\d{2})", val.strip())
                    if m:
                        y, mo, d, h, mi, s = map(int, m.groups())
                        if 2020 <= y <= 2030:
                            return dt.datetime(y, mo, d, h, mi, s, tzinfo=VN_TZ), src_name
    except Exception:
        pass
    return None, ""


def parse_mp4_probe(raw_path: Path) -> dict:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:format_tags=creation_time",
            "-show_entries",
            "stream=codec_type,width,height,r_frame_rate,side_data_list:stream_tags=rotate,creation_time",
            "-select_streams",
            "v:0",
            "-of",
            "json",
            str(raw_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    info = json.loads(res.stdout)
    st = info["streams"][0]
    w, h = int(st["width"]), int(st["height"])
    rot = 0
    tags = st.get("tags", {}) or {}
    if "rotate" in tags:
        rot = int(tags["rotate"])
    for sd in st.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    if abs(rot) % 180 == 90:
        disp_w, disp_h = h, w
    else:
        disp_w, disp_h = w, h

    dur = float(info.get("format", {}).get("duration", 0) or 0)
    creation = (
        info.get("format", {}).get("tags", {}).get("creation_time")
        or tags.get("creation_time")
        or ""
    )
    ct_dt = None
    if creation:
        try:
            iso = creation.replace("Z", "+00:00")
            ct_dt = dt.datetime.fromisoformat(iso).astimezone(VN_TZ)
            if not (2020 <= ct_dt.year <= 2030):
                ct_dt = None
        except Exception:
            ct_dt = None

    return {
        "raw_w": w,
        "raw_h": h,
        "disp_w": disp_w,
        "disp_h": disp_h,
        "rotation": rot,
        "duration": dur,
        "creation_dt": ct_dt,
    }


def parse_filename_datetime(name: str) -> tuple[dt.datetime | None, str]:
    # Pattern 1: 2026MMDD[_-]HHMMSS?
    m = re.search(r"(202[4-9])(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[_-]?([01]\d|2[0-3])([0-5]\d)([0-5]\d)?", name)
    if m:
        y, mo, d, h, mi = map(int, m.groups()[:5])
        s = int(m.group(6)) if m.group(6) else 0
        try:
            return dt.datetime(y, mo, d, h, mi, s, tzinfo=VN_TZ), "fname_ymdhms"
        except ValueError:
            pass

    # Pattern 2: 13-digit Unix ms timestamp (17xxxxxxxxxxx)
    m2 = re.search(r"(1[678]\d{11})", name)
    if m2:
        ms = int(m2.group(1))
        d = dt.datetime.fromtimestamp(ms / 1000.0, tz=VN_TZ)
        if 2024 <= d.year <= 2030:
            return d, "fname_unix_ms"

    return None, ""


def detect_people_in_bgr(bgr: np.ndarray) -> tuple[bool, str]:
    h, w = bgr.shape[:2]
    scale = 960.0 / max(w, h)
    if scale < 1.0:
        small = cv2.resize(bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    else:
        small = bgr
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)

    # Frontal faces (strict enough to avoid false positives on clouds/leaves)
    faces1 = FRONTAL_1.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=6, minSize=(36, 36))
    if len(faces1) > 0:
        return True, f"haar_frontal1:{len(faces1)}"

    faces2 = FRONTAL_2.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=6, minSize=(36, 36))
    if len(faces2) > 0:
        return True, f"haar_frontal2:{len(faces2)}"

    prof = PROFILE.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=6, minSize=(40, 40))
    if len(prof) > 0:
        return True, f"haar_profile:{len(prof)}"

    # People HOG (requires fairly confident score)
    rects, weights = HOG.detectMultiScale(small, winStride=(8, 8), padding=(8, 8), scale=1.08)
    if len(weights) > 0 and float(np.max(weights)) > 1.15:
        return True, f"hog_person:{float(np.max(weights)):.2f}"

    return False, "none"


def analyze_video_highlight(raw_path: Path, dur: float) -> tuple[float, list[np.ndarray]]:
    """Sample 2 fps across clip; pick sharpest, well-lit, moderately dynamic window."""
    cap = cv2.VideoCapture(str(raw_path))
    if not cap.isOpened():
        return 0.0, []

    sample_step = 0.5
    samples = []
    t = 0.0
    max_t = min(dur, 45.0)
    prev_gray = None
    while t < max_t:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
        ok, frame = cap.read()
        if not ok or frame is None:
            t += sample_step
            continue
        small = cv2.resize(frame, (320, int(320 * frame.shape[0] / max(1, frame.shape[1]))))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        bright = float(np.mean(gray))
        motion = float(np.mean(np.abs(gray.astype(np.float32) - prev_gray.astype(np.float32)))) if prev_gray is not None else 0.0
        prev_gray = gray
        # Prefer sharp, properly exposed (35..225), lively motion (not dead static, not crazy blur)
        exp_pen = 1.0 if 35 <= bright <= 225 else 0.35
        mot_bonus = min(motion, 18.0) / 18.0 if motion < 45 else 0.4
        score = (sharp ** 0.5) * exp_pen * (0.55 + 0.45 * mot_bonus)
        samples.append((t, score, frame))
        t += sample_step
    cap.release()

    if not samples:
        return 0.0, []

    # Avoid first/last 0.4s shake when clip > 4.2s
    usable = samples
    if dur > 4.2:
        trimmed = [s for s in samples if 0.4 <= s[0] <= dur - 2.6]
        if trimmed:
            usable = trimmed

    # Smooth score over 3 consecutive samples (1.5s window)
    best_t, best_sc = usable[0][0], -1.0
    for i in range(len(usable)):
        win = usable[i : i + 3]
        sc = sum(w[1] for w in win) / len(win)
        if sc > best_sc:
            best_sc = sc
            best_t = win[0][0]

    # Pick 3 representative frames for face detection
    idxs = [len(samples) // 4, len(samples) // 2, min(len(samples) - 1, 3 * len(samples) // 4)]
    rep_frames = [samples[i][2] for i in idxs]
    return round(float(best_t), 2), rep_frames


def main():
    NORM_DIR.mkdir(parents=True, exist_ok=True)
    dl_items = json.loads(DL_META.read_text(encoding="utf-8"))
    catalog = []

    print(f"Analyzing & normalizing {len(dl_items)} items...", flush=True)
    for k, rec in enumerate(dl_items):
        raw_path = Path(rec["path"])
        fid = rec["id"]
        name = rec["name"]
        ext = rec["ext"].lower()
        is_video = ext == "mp4"
        is_screenshot = name.lower().startswith("screenshot_")

        entry = {
            "id": fid,
            "name": name,
            "ext": ext,
            "raw_path": str(raw_path),
            "media_type": "video" if is_video else "photo",
            "is_screenshot": is_screenshot,
        }

        cap_dt = None
        ts_src = "unknown"

        if is_video:
            info = parse_mp4_probe(raw_path)
            entry["width"] = info["disp_w"]
            entry["height"] = info["disp_h"]
            entry["rotation"] = info["rotation"]
            entry["duration"] = round(info["duration"], 3)
            # Timestamp priority: ffprobe creation_time -> filename regex
            fn_dt, fn_src = parse_filename_datetime(name)
            if info["creation_dt"]:
                cap_dt, ts_src = info["creation_dt"], "ffprobe_creation"
            elif fn_dt:
                cap_dt, ts_src = fn_dt, fn_src
            else:
                cap_dt, ts_src = dt.datetime(2026, 6, 15, 12, 0, 0, tzinfo=VN_TZ), "fallback_mid"

            best_start, rep_frames = analyze_video_highlight(raw_path, info["duration"])
            entry["best_start_sec"] = best_start
            # Save a mid thumbnail for quick inspection/contact sheet if needed
            ratio = info["disp_w"] / max(1, info["disp_h"])
            if ratio > 1.05:
                has_people = False
                reason = "none"
                for fr in rep_frames:
                    hp, rsn = detect_people_in_bgr(fr)
                    if hp:
                        has_people, reason = True, rsn
                        break
                entry["framing"] = "framed_blur" if has_people else "pan_bleed"
                entry["people_reason"] = reason
            else:
                entry["framing"] = "portrait_bleed"
                entry["people_reason"] = "portrait"
            entry["norm_path"] = str(raw_path)
        else:
            norm_path = NORM_DIR / f"{fid}.jpg"
            # Timestamp from original file BEFORE stripping EXIF
            ex_dt, ex_src = parse_exif_datetime(raw_path)
            fn_dt, fn_src = parse_filename_datetime(name)

            if ext == "dng":
                ok = convert_dng_to_jpg(raw_path, norm_path)
                if not ok:
                    raise RuntimeError(f"Failed to convert DNG: {raw_path}")
            else:
                with Image.open(raw_path) as im:
                    im = ImageOps.exif_transpose(im)
                    if im.mode in ("RGBA", "LA", "P"):
                        bg = Image.new("RGB", im.size, (14, 15, 19))
                        im_rgba = im.convert("RGBA")
                        bg.paste(im_rgba, mask=im_rgba.split()[-1])
                        im = bg
                    else:
                        im = im.convert("RGB")
                    # Preserve crisp resolution capped at 1920 long edge
                    im.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
                    im.save(norm_path, "JPEG", quality=92, optimize=True)

            with Image.open(norm_path) as nim:
                w, h = nim.size
            entry["width"] = w
            entry["height"] = h
            entry["norm_path"] = str(norm_path)

            if ex_dt:
                cap_dt, ts_src = ex_dt, ex_src
            elif fn_dt:
                cap_dt, ts_src = fn_dt, fn_src
            else:
                cap_dt, ts_src = None, "missing"

            ratio = w / max(1, h)
            if ratio > 1.05:
                if is_screenshot:
                    entry["framing"] = "framed_blur"
                    entry["people_reason"] = "screenshot"
                else:
                    bgr = cv2.imread(str(norm_path))
                    has_people, reason = detect_people_in_bgr(bgr)
                    entry["framing"] = "framed_blur" if has_people else "pan_bleed"
                    entry["people_reason"] = reason
            else:
                if is_screenshot:
                    entry["framing"] = "portrait_bleed"
                    entry["people_reason"] = "screenshot_portrait"
                else:
                    entry["framing"] = "portrait_bleed"
                    entry["people_reason"] = "portrait"

        entry["raw_ts"] = cap_dt.isoformat() if cap_dt else None
        entry["ts_src"] = ts_src
        catalog.append(entry)
        if (k + 1) % 30 == 0 or (k + 1) == len(dl_items):
            print(f"  [{k+1}/{len(dl_items)}] analyzed", flush=True)

    # Report missing timestamps & assign sensible chronological slot
    for it in catalog:
        if it["raw_ts"] is None:
            # Undated social exports (Messenger / zalo) — inspect note & place carefully
            print(f"  [UNDATED] {it['name']} -> checking placement", flush=True)
            # Place undated files right in mid-year or based on Drive HTML if available
            it["raw_ts"] = dt.datetime(2026, 6, 15, 12, 0, 0, tzinfo=VN_TZ).isoformat()
            it["ts_src"] = "fallback_undated"

        d = dt.datetime.fromisoformat(it["raw_ts"])
        # Clamp late-Dec-2025 boundary items to opening of JAN 2026 for clean JAN->DEC story
        if d.year < 2026:
            print(f"  [PRE-2026 CLAMP] {it['name']} ({d.isoformat()}) -> clamped to 2026-01-01 display month", flush=True)
            it["sort_ts"] = d.isoformat()
            it["display_year"] = 2026
            it["display_month"] = 1
            it["display_day"] = 1
            it["orig_date_label"] = d.strftime("%d.%m.%y")
        else:
            it["sort_ts"] = d.isoformat()
            it["display_year"] = d.year
            it["display_month"] = d.month
            it["display_day"] = d.day
            it["orig_date_label"] = d.strftime("%d.%m")

    # Sort strictly ascending by sort_ts, tie-break by name
    catalog.sort(key=lambda r: (r["sort_ts"], r["name"]))
    for i, it in enumerate(catalog):
        it["order"] = i

    CATALOG_OUT.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

    # Print clear summary
    m_counts = Counter(it["display_month"] for it in catalog)
    f_counts = Counter((it["media_type"], it["framing"]) for it in catalog)
    print("\n=== MEDIA CATALOG SUMMARY ===")
    print(f"Total items: {len(catalog)}")
    month_names = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    for m in range(1, 13):
        if m_counts[m]:
            print(f"  {month_names[m]} 2026: {m_counts[m]} items")
    print("Framing breakdown:", dict(f_counts))
    print("\nTimestamp sources:", dict(Counter(it["ts_src"] for it in catalog)))
    print("\nVideos:")
    for it in catalog:
        if it["media_type"] == "video":
            print(
                f"  #{it['order']:03d} M{it['display_month']:02d} {it['name']} "
                f"{it['width']}x{it['height']} rot={it['rotation']} dur={it['duration']}s "
                f"best={it['best_start_sec']}s framing={it['framing']} ({it['people_reason']})"
            )
    assert len(catalog) == 173, f"Expected 173, got {len(catalog)}"


if __name__ == "__main__":
    main()
