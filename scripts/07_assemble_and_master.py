#!/usr/bin/env python3
"""Assemble all rendered segments hierarchically (per-month -> master) with Act-matched xfade,
record exact post-xfade timestamps for frame-accurate fast-forward clock tick-tock & Foley SFX,
download & crossfade 2-Act Archive.org Jamendo music, master to -14 LUFS / -1.5 dBTP,
and mux final out/recap-2026-9x16.mp4.
"""
import json
import math
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parent.parent
TIMELINE_PATH = ROOT / "work" / "timeline.json"
SEG_DIR = ROOT / "work" / "segments"
MONTH_DIR = ROOT / "work" / "months"
AUDIO_DIR = ROOT / "work" / "audio"
OUT_MP4 = ROOT / "out" / "recap-2026-9x16.mp4"
SFX_SYNC_OUT = ROOT / "work" / "sfx_events_synced.json"

SR = 48000
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

TRACK_1_CANDIDATES = [
    ("AlexGrohl - Set The Tone (jamendo-606819)", "https://archive.org/download/jamendo-606819/01-2261074-AlexGrohl-Set%20The%20Tone.mp3"),
    ("AlexGrohl - Golden Sand (jamendo-607088)", "https://archive.org/download/jamendo-607088/01-2261304-AlexGrohl-Golden%20Sand.mp3"),
]
TRACK_2_CANDIDATES = [
    ("Avigeia Avetian - Amber Skies Lofi (jamendo-622392)", "https://archive.org/download/jamendo-622392/01-2295638-Avigeia%20Avetian-Amber%20Skies%20_Lofi%20Chill_.mp3"),
    ("Janevo - Sunset Chill (jamendo-620090)", "https://archive.org/download/jamendo-620090/01-2290375-Janevo-Sunset%20Chill%20_Chill%20Hop_.mp3"),
]


def probe_dur(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(res.stdout.strip())


def _join_batch_direct(clips: list[tuple[Path, float, str, float]], out_path: Path) -> list[float]:
    """Single-pass ffmpeg xfade/concat for <=10 clips."""
    if len(clips) == 1:
        subprocess.run(["cp", str(clips[0][0]), str(out_path)], check=True)
        return [0.0]

    inputs = []
    for p, _, _, _ in clips:
        inputs.extend(["-i", str(p)])

    lines = []
    for i in range(len(clips)):
        lines.append(f"[{i}:v]settb=AVTB,fps=30,setsar=1,format=yuv420p[s{i}]")

    starts = [0.0]
    cur_label = "s0"
    cur_dur = clips[0][1]

    for i in range(1, len(clips)):
        _, d_i, t_name, t_dur = clips[i]
        ov = min(t_dur, cur_dur * 0.40, d_i * 0.40) if t_name not in ("none", "cut") and t_dur > 0.02 else 0.0
        next_label = f"v{i}"
        if ov >= 0.03:
            off = max(0.0, cur_dur - ov)
            allowed = {"fade", "wipeleft", "wiperight", "slideleft", "slideright", "smoothleft", "smoothright", "zoomin", "circleopen", "dissolve"}
            tr = t_name if t_name in allowed else "fade"
            lines.append(f"[{cur_label}][s{i}]xfade=transition={tr}:duration={ov:.3f}:offset={off:.3f}[{next_label}]")
            starts.append(round(off, 4))
            cur_dur = off + d_i
        else:
            lines.append(f"[{cur_label}][s{i}]concat=n=2:v=1:a=0[{next_label}]")
            starts.append(round(cur_dur, 4))
            cur_dur = cur_dur + d_i
        cur_label = next_label

    fc = ";".join(lines)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        *inputs,
        "-filter_complex", fc,
        "-map", f"[{cur_label}]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
        "-pix_fmt", "yuv420p", "-r", "30", "-an",
        str(out_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"xfade failed for {out_path}:\n{res.stderr[:1200]}")
    return starts


def join_clips_with_xfade(clips: list[tuple[Path, float, str, float]], out_path: Path, max_batch: int = 10) -> list[float]:
    """Join sequence of (path, dur, trans_in, trans_dur) via batched ffmpeg xfade.
    Limits each ffmpeg invocation to <=max_batch decoders and returns exact cumulative start timestamps.
    """
    assert len(clips) >= 1
    if len(clips) <= max_batch:
        return _join_batch_direct(clips, out_path)

    tmp_batches = []
    batch_inner_starts: list[list[float]] = []
    try:
        for b_idx, start_i in enumerate(range(0, len(clips), max_batch)):
            chunk = clips[start_i : start_i + max_batch]
            b_path = out_path.parent / f"_tmp_batch_{out_path.stem}_{b_idx:02d}.mp4"
            # Intra-batch join: first clip in chunk uses no overlap internally; outer join handles boundary transition
            adj_chunk = [(chunk[0][0], chunk[0][1], "none", 0.0)] + chunk[1:]
            inner_starts = _join_batch_direct(adj_chunk, b_path)
            b_dur = probe_dur(b_path)
            tmp_batches.append((b_path, b_dur, chunk[0][2], chunk[0][3]))
            batch_inner_starts.append(inner_starts)

        outer_starts = join_clips_with_xfade(tmp_batches, out_path, max_batch=max_batch)
        all_starts = []
        for b_outer, inners in zip(outer_starts, batch_inner_starts):
            for ins in inners:
                all_starts.append(round(b_outer + ins, 4))
        return all_starts
    finally:
        for b_path, _, _, _ in tmp_batches:
            b_path.unlink(missing_ok=True)


def download_track(candidates: list[tuple[str, str]], dest_mp3: Path) -> str:
    if dest_mp3.exists() and dest_mp3.stat().st_size > 200_000:
        return f"cached:{dest_mp3.name}"
    for label, url in candidates:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r, open(dest_mp3, "wb") as f:
                f.write(r.read())
            if dest_mp3.stat().st_size > 200_000:
                print(f"  [MUSIC] Downloaded {label} ({dest_mp3.stat().st_size / 1e6:.2f} MB)", flush=True)
                return label
        except Exception as e:
            print(f"  [MUSIC WARN] {label} failed: {e}", flush=True)
    raise RuntimeError(f"All music candidates failed for {dest_mp3.name}")


def decode_to_f32_stereo(src: Path, out_wav: Path) -> np.ndarray:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    sr, data = wavfile.read(str(out_wav))
    assert sr == SR
    arr = data.astype(np.float32) / 32768.0
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=-1)
    return arr


def trim_leading_silence(audio: np.ndarray, thresh_db: float = -36.0) -> np.ndarray:
    mono = np.max(np.abs(audio), axis=1)
    win = int(0.05 * SR)
    thresh = 10.0 ** (thresh_db / 20.0)
    for i in range(0, len(mono) - win, win):
        if np.sqrt(np.mean(mono[i : i + win] ** 2)) > thresh:
            start = max(0, i - int(0.05 * SR))
            return audio[start:]
    return audio


def loop_extend(audio: np.ndarray, target_len: int) -> np.ndarray:
    if len(audio) >= target_len:
        return audio[:target_len]
    xf = int(2.5 * SR)
    out = audio.copy()
    while len(out) < target_len:
        part = audio.copy()
        fade = np.linspace(0.0, 1.0, xf, dtype=np.float32)[:, None]
        overlap = out[-xf:] * np.cos(fade * math.pi * 0.5) + part[:xf] * np.sin(fade * math.pi * 0.5)
        out = np.concatenate([out[:-xf], overlap, part[xf:]], axis=0)
    return out[:target_len]


def stereo_pan(mono: np.ndarray, pan: float = 0.0) -> np.ndarray:
    angle = (np.clip(pan, -1.0, 1.0) + 1.0) * (math.pi / 4.0)
    return np.stack([mono * math.cos(angle), mono * math.sin(angle)], axis=-1).astype(np.float32)


def synth_clock_tick(is_tock: bool = False, seed: int = 1, pan: float = 0.0) -> np.ndarray:
    """Punchy mechanical watch/clock escapement tick or tock tuned to cut cleanly through music on phone speakers."""
    rng = np.random.default_rng(seed)
    dur = 0.055
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)

    if not is_tock:
        # Bright crisp "TICK" + warm wooden knock
        b1, a1 = signal.butter(3, [1850 / (SR / 2), 3100 / (SR / 2)], btype="band")
        b2, a2 = signal.butter(2, [4200 / (SR / 2), 7000 / (SR / 2)], btype="band")
        body = signal.lfilter(b1, a1, noise) * np.exp(-t * 115) * 1.25
        snap = signal.lfilter(b2, a2, noise) * np.exp(-t * 280) * 0.85
        knock = np.sin(2 * np.pi * 780 * t) * np.exp(-t * 145) * 0.55
        ping = np.sin(2 * np.pi * 2280 * t) * np.exp(-t * 220) * 0.36
        sig = body + snap + knock + ping
    else:
        # Slightly warmer/lower "TOCK" + lower wooden knock
        b1, a1 = signal.butter(3, [1350 / (SR / 2), 2350 / (SR / 2)], btype="band")
        b2, a2 = signal.butter(2, [3100 / (SR / 2), 5200 / (SR / 2)], btype="band")
        body = signal.lfilter(b1, a1, noise) * np.exp(-t * 115) * 1.22
        snap = signal.lfilter(b2, a2, noise) * np.exp(-t * 280) * 0.78
        knock = np.sin(2 * np.pi * 620 * t) * np.exp(-t * 145) * 0.55
        ping = np.sin(2 * np.pi * 1720 * t) * np.exp(-t * 210) * 0.34
        sig = body + snap + knock + ping

    # Fast 0.4ms click-free attack
    atk = max(1, int(0.0004 * SR))
    sig[:atk] *= np.linspace(0.0, 1.0, atk)
    mx = np.max(np.abs(sig)) + 1e-6
    return stereo_pan((sig / mx) * 0.95, pan)


def synth_foley(kind: str, seed: int = 42, pan: float = 0.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if kind == "tick":
        return synth_clock_tick(is_tock=False, seed=seed, pan=pan)
    if kind == "tock":
        return synth_clock_tick(is_tock=True, seed=seed, pan=pan)
    if kind == "shutter":
        # Classic mechanical camera shutter (dual crisp click + brief curtain)
        n = int(0.11 * SR)
        t = np.arange(n) / SR
        n1 = rng.standard_normal(n) * np.exp(-t * 210)
        b, a = signal.butter(2, [1500 / (SR / 2), 7000 / (SR / 2)], btype="band")
        c1 = signal.lfilter(b, a, n1)
        c2 = np.zeros(n)
        d = int(0.030 * SR)
        t2 = np.arange(n - d) / SR
        c2[d:] = signal.lfilter(b, a, rng.standard_normal(n - d) * np.exp(-t2 * 240)) * 0.80
        sig = c1 + c2
        sig /= (np.max(np.abs(sig)) + 1e-6)
        return stereo_pan(sig * 0.90, pan)
    if kind == "paper_flip":
        n = int(0.19 * SR)
        t = np.linspace(0, 1, n)
        noise = rng.standard_normal(n)
        b, a = signal.butter(2, [1100 / (SR / 2), 5400 / (SR / 2)], btype="band")
        sig = signal.lfilter(b, a, noise) * (np.sin(np.pi * t) ** 1.3)
        sig /= (np.max(np.abs(sig)) + 1e-6)
        return stereo_pan(sig * 0.78, pan)
    if kind == "whoosh":
        n = int(0.40 * SR)
        t = np.linspace(0, 1, n)
        noise = rng.standard_normal(n)
        b, a = signal.butter(3, [220 / (SR / 2), 2800 / (SR / 2)], btype="band")
        sw = signal.lfilter(b, a, noise) * (np.sin(np.pi * t) ** 1.7)
        sw /= (np.max(np.abs(sw)) + 1e-6)
        left = sw * np.linspace(0.95, 0.45, n)
        right = sw * np.linspace(0.45, 0.95, n)
        return np.stack([left, right], axis=-1).astype(np.float32) * 0.85
    if kind == "sub_drop":
        n = int(0.60 * SR)
        t = np.arange(n) / SR
        freq = 128 * np.exp(-t * 5.0) + 38
        phase = 2 * np.pi * np.cumsum(freq) / SR
        sig = np.sin(phase) * np.exp(-t * 4.8)
        atk = int(0.005 * SR)
        sig[:atk] *= np.linspace(0.0, 1.0, atk)
        return stereo_pan((sig * 0.88).astype(np.float32), 0.0)
    if kind == "chime":
        n = int(1.85 * SR)
        t = np.arange(n) / SR
        sig = (
            np.sin(2 * np.pi * 523.25 * t) * 0.45 * np.exp(-t * 1.9)
            + np.sin(2 * np.pi * 659.25 * t) * 0.34 * np.exp(-t * 2.1)
            + np.sin(2 * np.pi * 783.99 * t) * 0.30 * np.exp(-t * 2.4)
            + np.sin(2 * np.pi * 1046.5 * t) * 0.24 * np.exp(-t * 2.8)
        )
        atk = int(0.012 * SR)
        sig[:atk] *= np.linspace(0.0, 1.0, atk)
        sig /= (np.max(np.abs(sig)) + 1e-6)
        return stereo_pan((sig * 0.82).astype(np.float32), 0.0)
    return synth_clock_tick(False, seed, pan)


def add_event(buf: np.ndarray, t_sec: float, clip: np.ndarray, gain: float):
    idx = int(round(t_sec * SR))
    if idx < 0 or idx >= len(buf):
        return
    end = min(len(buf), idx + len(clip))
    buf[idx:end] += clip[: end - idx] * gain


def main():
    audio_only = "--audio-only" in sys.argv
    MONTH_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)

    tl = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
    segs = tl["segments"]
    silent_mp4 = ROOT / "work" / "video_silent.mp4"

    if audio_only and silent_mp4.exists() and SFX_SYNC_OUT.exists():
        cached_sync = json.loads(SFX_SYNC_OUT.read_text(encoding="utf-8"))
        total_dur = probe_dur(silent_mp4)
        seg_global_start = cached_sync["segment_starts"]
        act2_start_t = float(cached_sync["act2_start_sec"])
        act3_start_t = float(cached_sync["act3_start_sec"])
        print(f"[AUDIO-ONLY] Reusing {silent_mp4.name} ({total_dur:.2f}s) and synced timestamps...", flush=True)
    else:
        # 1. Verify all segments exist and probe actual durations
        for s in segs:
            p = SEG_DIR / f"{s['id']}.mp4"
            if not p.exists():
                raise FileNotFoundError(f"Missing segment: {p}")
            s["actual_dur"] = round(probe_dur(p), 4)
            s["path"] = str(p)

        # 2. Hierarchical assembly: per-month sub-videos first (keeps every xfade graph tiny!)
        intro_seg = segs[0]
        outro_seg = segs[-1]
        active_months = tl["active_months"]
        month_clips = []  # (path, dur, trans_in, trans_dur)
        month_local_starts: dict[int, dict[str, float]] = {}

        month_clips.append((Path(intro_seg["path"]), intro_seg["actual_dur"], "none", 0.0))

        def compute_expected_starts(clips_list: list[tuple[Path, float, str, float]]) -> tuple[list[float], float]:
            sts = [0.0]
            cd = clips_list[0][1]
            for i in range(1, len(clips_list)):
                _, di, tn, td = clips_list[i]
                ov = min(td, cd * 0.40, di * 0.40) if tn not in ("none", "cut") and td > 0.02 else 0.0
                if ov >= 0.03:
                    off = max(0.0, cd - ov)
                    sts.append(round(off, 4))
                    cd = off + di
                else:
                    sts.append(round(cd, 4))
                    cd = cd + di
            return sts, cd

        print(f"Assembling {len(active_months)} monthly sub-videos...", flush=True)
        for m in active_months:
            m_segs = [s for s in segs if s["month"] == m and not s["id"] in ("intro_000", "outro_999")]
            m_out = MONTH_DIR / f"month_{m:02d}.mp4"
            clips_spec = []
            for k, s in enumerate(m_segs):
                # Inside month, first item uses no internal overlap; month boundary transition handled at outer level
                t_in = s["transition_in"] if k > 0 else "none"
                t_d = float(s["trans_dur"]) if k > 0 else 0.0
                clips_spec.append((Path(s["path"]), s["actual_dur"], t_in, t_d))

            exp_starts, exp_dur = compute_expected_starts(clips_spec)
            reused = False
            if m_out.exists():
                try:
                    p_dur = probe_dur(m_out)
                    if abs(p_dur - exp_dur) < 0.35:
                        local_starts = exp_starts
                        m_dur = round(p_dur, 4)
                        reused = True
                    else:
                        m_out.unlink(missing_ok=True)
                except Exception:
                    m_out.unlink(missing_ok=True)
            if not reused:
                local_starts = join_clips_with_xfade(clips_spec, m_out)
                m_dur = round(probe_dur(m_out), 4)
            month_local_starts[m] = {s["id"]: ls for s, ls in zip(m_segs, local_starts)}
            # Transition into this month from the previous block (use month card's transition)
            card = m_segs[0]
            month_clips.append((m_out, m_dur, card["transition_in"], float(card["trans_dur"])))
            tag = " (cached)" if reused else ""
            print(f"  month_{m:02d}.mp4: {len(m_segs)} segs -> {m_dur:.2f}s{tag}", flush=True)

        month_clips.append((Path(outro_seg["path"]), outro_seg["actual_dur"], outro_seg["transition_in"], float(outro_seg["trans_dur"])))

        print(f"Joining Intro + {len(active_months)} months + Outro -> {silent_mp4.name}...", flush=True)
        outer_starts = join_clips_with_xfade(month_clips, silent_mp4)
        total_dur = probe_dur(silent_mp4)
        print(f"Silent master assembled: {total_dur:.2f}s", flush=True)

        # 3. Compute exact global start timestamp for every segment & every tile/cut reveal
        seg_global_start: dict[str, float] = {}
        seg_global_start["intro_000"] = outer_starts[0]
        for idx_m, m in enumerate(active_months):
            m_g0 = outer_starts[1 + idx_m]
            for sid, ls in month_local_starts[m].items():
                seg_global_start[sid] = round(m_g0 + ls, 4)
        seg_global_start["outro_999"] = outer_starts[-1]

        # Locate exact pivot timestamp where Act 2 starts (music crossfade!)
        act2_start_t = None
        act3_start_t = None
        for s in segs:
            gt = seg_global_start[s["id"]]
            if act2_start_t is None and s["act"] == 2:
                act2_start_t = gt
            if act3_start_t is None and s["act"] == 3:
                act3_start_t = gt
        if act2_start_t is None:
            act2_start_t = total_dur * 0.45
        if act3_start_t is None:
            act3_start_t = total_dur * 0.72

    # 4. Build synced SFX event list (fast-forward clock tick-tock in Act 1 -> thinning/soft in Act 2 -> silent in Act 3!)
    sfx_events = []
    tick_toggle = 0

    # Intro rhythmic cues: 2025->2026 flip + clock lead-in ticks into JAN
    sfx_events.append({"t": 0.58, "sfx": "shutter", "gain": 0.78})
    for kt in [1.65, 1.95, 2.25, 2.55, 2.85, 3.15, 3.45]:
        sfx_events.append({"t": round(kt, 3), "sfx": "tick" if tick_toggle % 2 == 0 else "tock", "gain": 0.76, "pan": -0.14 if tick_toggle % 2 == 0 else 0.14})
        tick_toggle += 1

    act2_spans = max(1.0, act3_start_t - act2_start_t)
    for s in segs:
        gt = seg_global_start[s["id"]]
        act = s["act"]
        stype = s["type"]

        if stype == "card_month":
            if act == 1:
                sfx_events.append({"t": round(gt, 3), "sfx": "whoosh", "gain": 0.82})
                sfx_events.append({"t": round(gt + 0.04, 3), "sfx": "sub_drop", "gain": 0.78})
            elif act == 2:
                sfx_events.append({"t": round(gt, 3), "sfx": "whoosh", "gain": 0.62})
            else:
                sfx_events.append({"t": round(gt, 3), "sfx": "paper_flip", "gain": 0.38})
        elif stype == "card_outro":
            sfx_events.append({"t": round(gt + 0.05, 3), "sfx": "shutter", "gain": 0.55})
            sfx_events.append({"t": round(gt + 0.18, 3), "sfx": "chime", "gain": 0.78})
        elif act == 1:
            # Crisp mechanical fast-forward clock tick-tock on EVERY fast cut & Bento tile pop!
            reveals = s.get("tile_reveal_times", [0.0])
            for ri, rt in enumerate(reveals):
                t_ev = gt + float(rt)
                kind = "tick" if tick_toggle % 2 == 0 else "tock"
                pan = -0.15 if tick_toggle % 2 == 0 else 0.15
                sfx_events.append({"t": round(t_ev, 3), "sfx": kind, "gain": 0.82 if stype != "video_clip" else 0.68, "pan": pan})
                # Accent camera shutter on flash entry or every 5th beat
                if (stype == "photo_flash" and ri == 0) or (tick_toggle % 5 == 0 and stype != "video_clip"):
                    sfx_events.append({"t": round(t_ev, 3), "sfx": "shutter", "gain": 0.68, "pan": 0.0})
                tick_toggle += 1
        elif act == 2:
            # Gradual deceleration: ticks thin out and fade softly into paper_flip / light shutter
            prog = max(0.0, min(1.0, (gt - act2_start_t) / act2_spans))
            tick_gain = 0.60 - prog * 0.36  # 0.60 -> 0.24
            reveals = s.get("tile_reveal_times", [0.0])
            for ri, rt in enumerate(reveals):
                t_ev = gt + float(rt)
                if stype == "photo_spread":
                    if prog < 0.75:
                        sfx_events.append({"t": round(t_ev, 3), "sfx": "paper_flip", "gain": round(0.68 - prog * 0.26, 3), "pan": -0.1 if ri % 2 == 0 else 0.1})
                    if prog < 0.55 and ri == 0:
                        sfx_events.append({"t": round(t_ev, 3), "sfx": "tick" if tick_toggle % 2 == 0 else "tock", "gain": round(tick_gain, 3), "pan": -0.12 if tick_toggle % 2 == 0 else 0.12})
                        tick_toggle += 1
                elif stype == "photo_single":
                    if prog < 0.65:
                        sfx_events.append({"t": round(t_ev, 3), "sfx": "tick" if tick_toggle % 2 == 0 else "tock", "gain": round(tick_gain, 3), "pan": -0.12 if tick_toggle % 2 == 0 else 0.12})
                        tick_toggle += 1
                    else:
                        sfx_events.append({"t": round(t_ev, 3), "sfx": "paper_flip", "gain": 0.42})
        # Act 3: ZERO ticking — pure serene Lo-fi Piano!

    # Pick the Month Chapter Card closest to 50% of actual total duration for balanced 2-Act music shift
    month_card_starts = [
        (seg_global_start[s["id"]], s["id"])
        for s in segs
        if s["type"] == "card_month"
    ]
    music_pivot_t, music_pivot_id = min(month_card_starts, key=lambda x: abs(x[0] - 0.50 * total_dur))

    sync_payload = {
        "total_duration": round(total_dur, 4),
        "act2_start_sec": round(act2_start_t, 4),
        "act3_start_sec": round(act3_start_t, 4),
        "music_pivot_sec": round(music_pivot_t, 4),
        "music_pivot_card": music_pivot_id,
        "segment_starts": seg_global_start,
        "sfx_events_count": len(sfx_events),
        "sfx_events": sfx_events,
    }
    SFX_SYNC_OUT.write_text(json.dumps(sync_payload, indent=2), encoding="utf-8")
    print(f"Synced {len(sfx_events)} SFX events (Act 2 @ {act2_start_t:.2f}s, Act 3 @ {act3_start_t:.2f}s, Music pivot @ {music_pivot_t:.2f}s [{music_pivot_id}])", flush=True)

    # 5. Download & prepare 2-Act Instrumental Soundtrack
    print("Preparing 2-Act instrumental soundtrack...", flush=True)
    t1_mp3 = AUDIO_DIR / "track1_upbeat.mp3"
    t2_mp3 = AUDIO_DIR / "track2_lofi.mp3"
    name1 = download_track(TRACK_1_CANDIDATES, t1_mp3)
    name2 = download_track(TRACK_2_CANDIDATES, t2_mp3)
    print(f"  Track 1: {name1}", flush=True)
    print(f"  Track 2: {name2}", flush=True)

    a1 = trim_leading_silence(decode_to_f32_stereo(t1_mp3, AUDIO_DIR / "track1.wav"))
    a2 = trim_leading_silence(decode_to_f32_stereo(t2_mp3, AUDIO_DIR / "track2.wav"))

    total_samples = int(round(total_dur * SR))
    # Smooth 5.0s equal-power crossfade centered on the midpoint Month Chapter Card
    xf_dur = 5.0
    xf_samples = int(xf_dur * SR)
    pivot_sample = int(round(music_pivot_t * SR))
    pivot_sample = max(xf_samples, min(total_samples - xf_samples, pivot_sample))

    t1_need = pivot_sample + xf_samples // 2
    t2_need = total_samples - (pivot_sample - xf_samples // 2)

    a1_seg = loop_extend(a1, t1_need)
    a2_seg = loop_extend(a2, t2_need)

    # Normalize each track's RMS cleanly before crossfading so loudness stays cohesive
    def norm_rms(x: np.ndarray, target_rms: float = 0.16) -> np.ndarray:
        rms = float(np.sqrt(np.mean(x ** 2)) + 1e-6)
        return np.clip(x * (target_rms / rms), -0.98, 0.98)

    a1_seg = norm_rms(a1_seg, 0.145)
    a2_seg = norm_rms(a2_seg, 0.135)  # slightly gentler warm ending bed

    # Subtle low-pass warm sweep on Track 1 tail during crossfade
    sos_warm = signal.butter(3, 6200 / (SR / 2), btype="low", output="sos")
    tail_warm = signal.sosfiltfilt(sos_warm, a1_seg[-xf_samples:], axis=0)
    fade = np.linspace(0.0, 1.0, xf_samples, dtype=np.float32)[:, None]
    a1_tail = a1_seg[-xf_samples:] * (1.0 - fade) + tail_warm * fade

    music_bus = np.zeros((total_samples, 2), dtype=np.float32)
    t1_start_end = pivot_sample - xf_samples // 2
    music_bus[:t1_start_end] = a1_seg[:t1_start_end]
    music_bus[t1_start_end : t1_start_end + xf_samples] = (
        a1_tail * np.cos(fade * math.pi * 0.5) + a2_seg[:xf_samples] * np.sin(fade * math.pi * 0.5)
    )
    rem_len = total_samples - (t1_start_end + xf_samples)
    music_bus[t1_start_end + xf_samples :] = a2_seg[xf_samples : xf_samples + rem_len]

    # Clean 0.3s fade-in and 3.0s fade-out at Outro
    fi = int(0.30 * SR)
    fo = min(total_samples, int(3.0 * SR))
    music_bus[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    music_bus[-fo:] *= (np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 1.4)[:, None]

    # 6. Synthesize SFX bus aligned exactly to post-xfade timestamps
    sfx_bus = np.zeros((total_samples, 2), dtype=np.float32)
    for k, ev in enumerate(sfx_events):
        clip = synth_foley(ev["sfx"], seed=100 + k, pan=float(ev.get("pan", 0.0)))
        add_event(sfx_bus, float(ev["t"]), clip, float(ev["gain"]))

    # Crisp micro-ducking on music so ticks, shutters, and transitions punch cleanly through
    duck_env = np.ones(total_samples, dtype=np.float32)
    for ev in sfx_events:
        kind = ev["sfx"]
        c = int(round(float(ev["t"]) * SR))
        if kind in ("whoosh", "sub_drop"):
            w0, w1 = max(0, c - int(0.03 * SR)), min(total_samples, c + int(0.34 * SR))
            if w1 > w0:
                duck_env[w0:w1] = np.minimum(duck_env[w0:w1], 0.62)
        elif kind in ("tick", "tock", "shutter"):
            w0, w1 = max(0, c - int(0.005 * SR)), min(total_samples, c + int(0.045 * SR))
            if w1 > w0:
                duck_env[w0:w1] = np.minimum(duck_env[w0:w1], 0.78)
    # Smooth duck envelope (short 12ms window keeps transient punch crisp)
    duck_win = int(0.012 * SR)
    if duck_win > 1:
        duck_env = np.convolve(duck_env, np.ones(duck_win, dtype=np.float32) / duck_win, mode="same")

    sfx_scaled = sfx_bus * 1.45
    # Quantitative per-act SFX vs Music level report
    for label, t0, t1 in [
        ("Act 1", 0.0, act2_start_t),
        ("Act 2", act2_start_t, act3_start_t),
        ("Act 3", act3_start_t, total_dur),
    ]:
        i0, i1 = max(0, int(t0 * SR)), min(total_samples, int(t1 * SR))
        if i1 > i0:
            s_rms = float(np.sqrt(np.mean(sfx_scaled[i0:i1] ** 2)))
            s_pk = float(np.max(np.abs(sfx_scaled[i0:i1])))
            m_rms = float(np.sqrt(np.mean((music_bus[i0:i1] * duck_env[i0:i1, None]) ** 2)))
            print(f"  [LEVEL {label}] SFX rms={s_rms:.4f} peak={s_pk:.3f} | Music rms={m_rms:.4f}", flush=True)

    mix = music_bus * duck_env[:, None] + sfx_scaled
    mix = np.tanh(mix * 1.05) * 0.94

    raw_mix_wav = AUDIO_DIR / "raw_mix.wav"
    wavfile.write(str(raw_mix_wav), SR, np.int16(np.clip(mix, -1.0, 1.0) * 32767))

    # 7. Two-pass broadcast loudness mastering to -14 LUFS / <= -1.5 dBTP (clean limiter protects AAC inter-sample peaks)
    print("Mastering audio to -14 LUFS / <= -1.5 dBTP (2-pass loudnorm + limiter)...", flush=True)
    p1 = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_mix_wav),
            "-af", "loudnorm=I=-14:TP=-2.0:LRA=9:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True,
    )
    js_start = p1.stderr.rfind("{")
    js_end = p1.stderr.rfind("}") + 1
    stats = json.loads(p1.stderr[js_start:js_end])
    master_wav = AUDIO_DIR / "master_audio.wav"
    ln_filter = (
        f"loudnorm=I=-14:TP=-2.0:LRA=9:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=false:print_format=summary,"
        f"alimiter=limit=0.794:attack=1:release=40:level=disabled"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mix_wav),
            "-af", ln_filter, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(master_wav),
        ],
        check=True,
    )

    # 8. Final mux
    print(f"Muxing final MP4 -> {OUT_MP4}...", flush=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(silent_mp4),
            "-i", str(master_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
            "-shortest", "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        check=True,
    )
    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"DONE! {OUT_MP4} ({total_dur:.2f}s, {size_mb:.1f} MB)", flush=True)


if __name__ == "__main__":
    main()
