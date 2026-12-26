#!/usr/bin/env python3
"""Build strictly chronological 3-Act timeline covering ALL 173 media items.
- Act 1 (~40% items): fast Bento grids (2/3/4-up), rapid flash-cuts (0.30-0.36s/photo), punchy video highlights (1.5-1.9s)
- Act 2 (~30% items): staggered editorial/Polaroid spreads, mid-paced singles (0.95-1.35s), videos (2.2-2.7s)
- Act 3 (~30% items): calm diptychs & warm slow Ken Burns singles (1.6-2.4s), contemplative videos (3.2-3.8s)
"""
import datetime as dt
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "work" / "media_catalog.json"
TIMELINE_OUT = ROOT / "work" / "timeline.json"

MONTH_NAMES = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
MONTH_FULL = [
    "", "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE",
    "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER"
]


def parse_sort_ts(item: dict) -> float:
    return dt.datetime.fromisoformat(item["sort_ts"]).timestamp()


def act_for_month_or_index(idx: int, total: int) -> int:
    # Divide 173 items cleanly: ~40% Act 1, ~30% Act 2, ~30% Act 3
    if idx < round(total * 0.40):
        return 1
    if idx < round(total * 0.70):
        return 2
    return 3


def chunk_photo_burst(items: list[dict], act: int, seg_list: list[dict], month: int, counter_ref: list[int]):
    """Convert a consecutive burst of photos (taken <= 180s apart) into editorial segments."""
    n = len(items)
    pos = 0
    burst_toggle = 0

    if act == 1:
        # High energy: Bento grids (2/3/4-up) + flash-cuts for 5+ bursts
        while pos < n:
            rem = n - pos
            if rem == 1:
                it = items[pos]
                dur = 0.56 if counter_ref[0] % 2 == 0 else 0.62
                seg_list.append({
                    "id": f"m{month:02d}_s{counter_ref[0]:03d}_photo",
                    "type": "photo_single",
                    "month": month,
                    "act": 1,
                    "energy": "high",
                    "items": [it],
                    "duration": dur,
                    "transition_in": "zoomin" if counter_ref[0] % 3 == 0 else "slideleft",
                    "trans_dur": 0.12,
                    "tile_reveal_times": [0.0],
                    "tick_style": "fast",
                })
                pos += 1
                counter_ref[0] += 1
            elif rem >= 5 and burst_toggle % 2 == 1:
                # Rapid flash-cut sequence (up to 6 photos per flash block)
                take = min(rem, 5)
                sub = items[pos : pos + take]
                per = 0.34 if take <= 4 else 0.32
                cuts = [round(i * per, 3) for i in range(take)]
                seg_list.append({
                    "id": f"m{month:02d}_s{counter_ref[0]:03d}_flash",
                    "type": "photo_flash",
                    "month": month,
                    "act": 1,
                    "energy": "high",
                    "items": sub,
                    "per_photo_dur": per,
                    "duration": round(take * per, 3),
                    "transition_in": "cut",
                    "trans_dur": 0.0,
                    "tile_reveal_times": cuts,
                    "tick_style": "fast",
                })
                pos += take
                counter_ref[0] += 1
                burst_toggle += 1
            else:
                take = 4 if rem >= 4 else (3 if rem == 3 else 2)
                sub = items[pos : pos + take]
                step = 0.28
                reveals = [round(i * step, 3) for i in range(take)]
                dur = round((take - 1) * step + 0.56, 3)
                seg_list.append({
                    "id": f"m{month:02d}_s{counter_ref[0]:03d}_bento{take}",
                    "type": "photo_bento",
                    "month": month,
                    "act": 1,
                    "energy": "high",
                    "items": sub,
                    "duration": dur,
                    "transition_in": "fade" if counter_ref[0] % 2 == 0 else "zoomin",
                    "trans_dur": 0.12,
                    "tile_reveal_times": reveals,
                    "tick_style": "fast",
                })
                pos += take
                counter_ref[0] += 1
                burst_toggle += 1

    elif act == 2:
        # Mid energy: Staggered Editorial / Polaroid spreads (2-3 up) & mid-paced singles
        while pos < n:
            rem = n - pos
            if rem == 1:
                it = items[pos]
                dur = 1.05 if it["framing"] == "portrait_bleed" else 1.25
                seg_list.append({
                    "id": f"m{month:02d}_s{counter_ref[0]:03d}_photo",
                    "type": "photo_single",
                    "month": month,
                    "act": 2,
                    "energy": "mid",
                    "items": [it],
                    "duration": dur,
                    "transition_in": "smoothleft" if counter_ref[0] % 2 == 0 else "fade",
                    "trans_dur": 0.28,
                    "tile_reveal_times": [0.0],
                    "tick_style": "soft",
                })
                pos += 1
                counter_ref[0] += 1
            else:
                take = 3 if (rem == 3 or (rem >= 5 and burst_toggle % 2 == 0)) else 2
                sub = items[pos : pos + take]
                step = 0.44
                reveals = [round(i * step, 3) for i in range(take)]
                dur = round((take - 1) * step + 0.92, 3)
                seg_list.append({
                    "id": f"m{month:02d}_s{counter_ref[0]:03d}_spread{take}",
                    "type": "photo_spread",
                    "month": month,
                    "act": 2,
                    "energy": "mid",
                    "items": sub,
                    "duration": dur,
                    "transition_in": "fade",
                    "trans_dur": 0.28,
                    "tile_reveal_times": reveals,
                    "tick_style": "paper",
                })
                pos += take
                counter_ref[0] += 1
                burst_toggle += 1

    else:
        # Act 3: Calm energy — slow Ken Burns singles (1.6-2.4s) & serene diptychs (2.2-2.8s)
        while pos < n:
            rem = n - pos
            if rem >= 2 and all(it["framing"] == "portrait_bleed" for it in items[pos : pos + 2]):
                take = 2
                sub = items[pos : pos + take]
                reveals = [0.0, 0.55]
                dur = 2.40
                seg_list.append({
                    "id": f"m{month:02d}_s{counter_ref[0]:03d}_diptych",
                    "type": "photo_diptych",
                    "month": month,
                    "act": 3,
                    "energy": "calm",
                    "items": sub,
                    "duration": dur,
                    "transition_in": "fade",
                    "trans_dur": 0.50,
                    "tile_reveal_times": reveals,
                    "tick_style": "none",
                })
                pos += take
                counter_ref[0] += 1
            else:
                it = items[pos]
                if it["framing"] == "pan_bleed":
                    dur = 2.25
                elif it["framing"] == "framed_blur":
                    dur = 2.00
                else:
                    dur = 1.75 if counter_ref[0] % 2 == 0 else 1.95
                seg_list.append({
                    "id": f"m{month:02d}_s{counter_ref[0]:03d}_photo",
                    "type": "photo_single",
                    "month": month,
                    "act": 3,
                    "energy": "calm",
                    "items": [it],
                    "duration": dur,
                    "transition_in": "fade",
                    "trans_dur": 0.50,
                    "tile_reveal_times": [0.0],
                    "tick_style": "none",
                })
                pos += 1
                counter_ref[0] += 1


def main():
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    total_items = len(catalog)
    assert total_items == 173, f"Expected 173 catalog items, got {total_items}"

    # Group by display_month preserving chronological order
    months_map: dict[int, list[dict]] = defaultdict(list)
    for it in catalog:
        months_map[it["display_month"]].append(it)

    active_months = sorted(months_map.keys())
    # Assign act smoothly at month boundaries closest to 40% / 70% cumulative items so the
    # energy & music shift lands cleanly on a Month Chapter Card!
    month_acts: dict[int, int] = {}
    cum = 0
    act2_start_month = None
    act3_start_month = None
    for m in active_months:
        frac_before = cum / total_items
        cum += len(months_map[m])
        if act2_start_month is None and frac_before >= 0.36:
            act2_start_month = m
        if act3_start_month is None and frac_before >= 0.66:
            act3_start_month = m

    for m in active_months:
        if act2_start_month is not None and m < act2_start_month:
            month_acts[m] = 1
        elif act3_start_month is not None and m < act3_start_month:
            month_acts[m] = 2
        else:
            month_acts[m] = 3

    print("Month -> Act assignment (aligned to Month Card boundaries):")
    for m in active_months:
        print(f"  {MONTH_NAMES[m]} 2026: {len(months_map[m]):2d} items -> Act {month_acts[m]}")

    segments: list[dict] = []

    # Intro card
    segments.append({
        "id": "intro_000",
        "type": "card_intro",
        "month": 0,
        "act": 1,
        "energy": "high",
        "items": [],
        "duration": 3.80,
        "transition_in": "none",
        "trans_dur": 0.0,
        "card_params": {
            "total_items": total_items,
            "months_count": len(active_months),
        },
        "tick_style": "intro",
    })

    for m in active_months:
        m_items = months_map[m]
        act = month_acts[m]
        energy = {1: "high", 2: "mid", 3: "calm"}[act]
        card_dur = {1: 1.05, 2: 1.25, 3: 1.55}[act]
        card_trans = {1: 0.14, 2: 0.28, 3: 0.50}[act]

        segments.append({
            "id": f"m{m:02d}_000_card",
            "type": "card_month",
            "month": m,
            "act": act,
            "energy": energy,
            "items": [],
            "duration": card_dur,
            "transition_in": "zoomin" if act == 1 else "fade",
            "trans_dur": card_trans,
            "card_params": {
                "month_num": m,
                "month_abbr": MONTH_NAMES[m],
                "month_full": MONTH_FULL[m],
                "count": len(m_items),
                "act": act,
                "progress": round(active_months.index(m) / max(1, len(active_months) - 1), 3),
            },
            "tick_style": "chapter",
        })

        # Split month items into runs of photos vs standalone video clips
        # Within photo runs, cluster consecutive photos <= 180s apart as bursts
        counter_ref = [1]
        i = 0
        while i < len(m_items):
            it = m_items[i]
            if it["media_type"] == "video":
                clip_dur = float(it["duration"])
                if act == 1:
                    target = min(clip_dur, 1.75)
                    t_in, t_d = "slideleft", 0.12
                elif act == 2:
                    target = min(clip_dur, 2.50)
                    t_in, t_d = "fade", 0.28
                else:
                    target = min(clip_dur, 3.60)
                    t_in, t_d = "fade", 0.50
                target = max(1.0, round(target, 3))
                # Ensure best_start_sec fits inside clip_dur - target
                best_start = float(it.get("best_start_sec", 0.0))
                if best_start + target > clip_dur:
                    best_start = max(0.0, clip_dur - target)
                it_copy = dict(it)
                it_copy["trim_start"] = round(best_start, 3)
                it_copy["trim_dur"] = round(min(target, clip_dur), 3)
                segments.append({
                    "id": f"m{m:02d}_s{counter_ref[0]:03d}_video",
                    "type": "video_clip",
                    "month": m,
                    "act": act,
                    "energy": energy,
                    "items": [it_copy],
                    "duration": it_copy["trim_dur"],
                    "transition_in": t_in,
                    "trans_dur": t_d,
                    "tile_reveal_times": [0.0],
                    "tick_style": "none" if act == 3 else "soft",
                })
                counter_ref[0] += 1
                i += 1
            else:
                # Accumulate consecutive photos taken within <= 180s of the previous photo
                burst = [it]
                last_ts = parse_sort_ts(it)
                i += 1
                while i < len(m_items) and m_items[i]["media_type"] == "photo":
                    cur_ts = parse_sort_ts(m_items[i])
                    if abs(cur_ts - last_ts) <= 180.0:
                        burst.append(m_items[i])
                        last_ts = cur_ts
                        i += 1
                    else:
                        break
                chunk_photo_burst(burst, act, segments, m, counter_ref)

    # Outro card
    segments.append({
        "id": "outro_999",
        "type": "card_outro",
        "month": 13,
        "act": 3,
        "energy": "calm",
        "items": [],
        "duration": 4.60,
        "transition_in": "fade",
        "trans_dur": 0.65,
        "card_params": {
            "total_items": total_items,
            "months_count": len(active_months),
        },
        "tick_style": "outro",
    })

    # Verify 100% coverage & zero duplicates
    used_ids = []
    for seg in segments:
        for it in seg["items"]:
            used_ids.append(it["id"])
    expected_ids = {it["id"] for it in catalog}
    assert len(used_ids) == len(set(used_ids)), f"Duplicate item IDs in timeline! {len(used_ids)} vs {len(set(used_ids))}"
    assert set(used_ids) == expected_ids, f"Missing/extra IDs: missing={len(expected_ids - set(used_ids))}, extra={len(set(used_ids) - expected_ids)}"

    # Compute rough duration accounting for xfade overlaps
    est_dur = 0.0
    act2_est_t = None
    act3_est_t = None
    for idx, seg in enumerate(segments):
        if act2_est_t is None and seg["act"] == 2:
            act2_est_t = est_dur
        if act3_est_t is None and seg["act"] == 3:
            act3_est_t = est_dur
        overlap = seg["trans_dur"] if idx > 0 else 0.0
        est_dur = max(0.0, est_dur - overlap) + seg["duration"]

    summary = {
        "total_items": total_items,
        "active_months": active_months,
        "month_acts": {str(k): v for k, v in month_acts.items()},
        "act2_start_month": act2_start_month,
        "act3_start_month": act3_start_month,
        "total_segments": len(segments),
        "estimated_duration_sec": round(est_dur, 2),
        "estimated_act2_start_sec": round(act2_est_t or 0.0, 2),
        "estimated_act3_start_sec": round(act3_est_t or 0.0, 2),
        "segments": segments,
    }
    TIMELINE_OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Segment type counts
    from collections import Counter
    tc = Counter((s["act"], s["type"]) for s in segments)
    print(f"\n=== TIMELINE SUMMARY ===")
    print(f"Total segments: {len(segments)}")
    print(f"Estimated duration: {est_dur:.1f}s (Act 2 @ ~{act2_est_t:.1f}s, Act 3 @ ~{act3_est_t:.1f}s)")
    print("Coverage check: 173/173 unique items ✓")
    for k, v in sorted(tc.items()):
        print(f"  Act {k[0]} {k[1]:14s}: {v}")


if __name__ == "__main__":
    main()
