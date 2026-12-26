#!/usr/bin/env python3
"""Download all 173 files from Google Drive manifest with validation & retries."""
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "manifest" / "drive_items.json"
RAW_DIR = ROOT / "work" / "raw"
DL_META = ROOT / "work" / "download_status.json"

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


def safe_filename(name: str) -> str:
    # Keep readable ASCII/Unicode safe filename without slashes
    s = name.replace("/", "_").replace("\\", "_").replace("\x00", "")
    s = re.sub(r"[^\w.\-()× ]+", "_", s)
    return s.strip()


def validate_file(path: Path, ext: str) -> tuple[bool, str]:
    if not path.exists() or path.stat().st_size == 0:
        return False, "empty_or_missing"
    with open(path, "rb") as f:
        head = f.read(64)
    low = head.lstrip().lower()
    if low.startswith(b"<!doctype") or low.startswith(b"<html"):
        return False, "html_response"

    if ext in ("jpg", "jpeg", "png", "webp"):
        try:
            with Image.open(path) as im:
                im.verify()
            return True, f"image_ok:{path.stat().st_size}"
        except Exception as e:
            return False, f"pil_error:{e}"
    elif ext == "mp4":
        try:
            res = subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=codec_name,width,height",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "json",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if res.returncode != 0:
                return False, f"ffprobe_fail:{res.stderr[:120]}"
            info = json.loads(res.stdout)
            dur = float(info.get("format", {}).get("duration", 0) or 0)
            streams = info.get("streams", [])
            if not streams or dur <= 0:
                return False, f"no_video_or_zero_dur:{info}"
            return True, f"mp4_ok:{dur:.2f}s:{path.stat().st_size}"
        except Exception as e:
            return False, f"ffprobe_exc:{e}"
    elif ext == "dng":
        # Check TIFF magic bytes (II*\0 or MM\0*)
        if head[:4] in (b"II*\x00", b"MM\x00*"):
            return True, f"dng_tiff_ok:{path.stat().st_size}"
        return False, f"dng_bad_magic:{head[:8]!r}"
    else:
        return True, f"other_ok:{path.stat().st_size}"


def download_one(idx: int, item: dict) -> dict:
    fid = item["id"]
    name = item["name"]
    ext = item.get("ext", "").lower() or Path(name).suffix.lstrip(".").lower()
    fname = f"{idx:03d}_{safe_filename(name)}"
    dest = RAW_DIR / fname

    # Reuse if already valid
    ok, msg = validate_file(dest, ext)
    if ok:
        return {
            "idx": idx,
            "id": fid,
            "name": name,
            "ext": ext,
            "path": str(dest),
            "ok": True,
            "cached": True,
            "info": msg,
            "bytes": dest.stat().st_size,
        }

    urls = [
        f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t",
        f"https://drive.google.com/uc?export=download&confirm=t&id={fid}",
    ]
    last_err = ""
    for attempt in range(4):
        url = urls[attempt % len(urls)]
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as out:
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    out.write(chunk)
            ok, msg = validate_file(tmp, ext)
            if ok:
                os.replace(tmp, dest)
                return {
                    "idx": idx,
                    "id": fid,
                    "name": name,
                    "ext": ext,
                    "path": str(dest),
                    "ok": True,
                    "cached": False,
                    "info": msg,
                    "bytes": dest.stat().st_size,
                }
            else:
                last_err = f"validate_failed:{msg}"
                if tmp.exists():
                    tmp.unlink()
        except Exception as e:
            last_err = f"exc:{e}"
            if tmp.exists():
                tmp.unlink()
        time.sleep(1.5 * (2 ** min(attempt, 2)))

    return {
        "idx": idx,
        "id": fid,
        "name": name,
        "ext": ext,
        "path": str(dest),
        "ok": False,
        "info": last_err,
        "bytes": 0,
    }


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    print(f"Downloading {len(items)} items into {RAW_DIR} ...", flush=True)

    results = []
    done = 0
    failed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(download_one, i, it): (i, it) for i, it in enumerate(items)}
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            results.append(res)
            done += 1
            if not res["ok"]:
                failed.append(res)
                print(f"  [FAIL] {res['idx']:03d} {res['name']} -> {res['info']}", flush=True)
            elif done % 20 == 0 or done == len(items):
                print(f"  [{done}/{len(items)}] downloaded/verified ({len(failed)} failed)", flush=True)

    results.sort(key=lambda r: r["idx"])
    DL_META.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    total_bytes = sum(r.get("bytes", 0) for r in results)
    ok_count = sum(1 for r in results if r["ok"])
    print(f"Summary: {ok_count}/{len(items)} valid, total {total_bytes / (1024*1024):.1f} MB", flush=True)
    if failed:
        print("FAILED ITEMS:")
        for f in failed:
            print(" ", f["id"], f["name"], f["info"])
        sys.exit(1)
    assert ok_count == len(items) == 173, f"Expected 173 valid downloads, got {ok_count}"
    print("ALL 173 FILES DOWNLOADED & VERIFIED!")


if __name__ == "__main__":
    main()
