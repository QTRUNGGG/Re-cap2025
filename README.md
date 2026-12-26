# 2026 Personal Recap (`9:16` Bright Liquid Glass)

Hybrid video recap pipeline combining **`explainer-video`** (deterministic HTML5 Canvas graphic cards) and **`ffmpeg` + OpenCV/Pillow/SciPy** (photo collages, video highlights, smooth `xfade` assembly, synced clock-tick SFX, and `-14.0 LUFS` audio mastering).

## Final Output Specs
- **Resolution & Aspect:** `1080 × 1920` (`9:16` vertical, Reels / TikTok / Shorts)
- **Codec & Frame Rate:** `H.264 (yuv420p)`, `30 fps`, `AAC 192 kbps / 48 kHz Stereo`
- **Duration:** `169.27s` (`~2:49`) — covers **173 / 173** moments chronologically across 11 active months (`JAN`–`DEC` 2026)
- **File Size:** `244.3 MB` (`12.1 Mbps`)
- **Loudness:** `-14.0 LUFS` integrated · `5.6 LU` LRA · `-2.7 dBFS` true peak

## Visual Style
- **Bright 2026 Liquid Glass × Daylight Editorial** — luminous seasonal pastel aurora meshes, zero lines/grids/timeline bars, real hero photo cards on Intro & Month cards, frosted white Liquid Glass date capsules (`Mar 01`), bright frosted blur for landscape people shots.
- **Typography:** `Instrument Serif Italic` × `Poppins` (`Medium` / `SemiBold` / `Bold` / `ExtraBold`, bundled in `assets/fonts/`).

## Audio & Pacing Arc
- **3-Act Energy Arc:** Fast high-energy Bento bursts & snaps in `JAN–APR` → Polaroid spreads & easing tempo in `MAY–SEP` → calm sunlit diptychs, warm slow Ken Burns & longer clips in `OCT–DEC`.
- **Original Video Audio:** 100% muted (`-an`).
- **Soundtrack (Creative Commons BY-NC-ND 3.0 via Internet Archive / Jamendo):**
  - Act 1–2 (`0.0s – 90.9s`): **AlexGrohl — *Set The Tone*** (`jamendo-606819`)
  - Act 3 (`90.9s – 169.3s`): **Avigeia Avetian — *Amber Skies (Lofi Chill)*** (`jamendo-622392`)
  - Seamless `5.0s` equal-power crossfade + gentle low-pass warmth sweep centered at the `October 2026` chapter card (`90.89s`).
- **Synced SFX (`160` cues locked to post-`xfade` cut timestamps):**
  - Act 1: fast-forward mechanical clock `tick`/`tock` + `shutter` + `whoosh` / `sub_drop`.
  - Act 2: gradual deceleration into softer ticks and `paper_flip`.
  - Act 3: zero ticking — pure warm Lo-fi Piano + subtle `chime` at **`thank you, 2026.`**.

## Pipeline Scripts
1. `scripts/01_download_media.py` — Parallel download & validation of all 173 items from `manifest/drive_items.json`.
2. `scripts/02_analyze_media.py` — EXIF transpose, `.dng` conversion via `dcraw`, UTC+7 timestamp extraction, OpenCV face/person smart framing, and MP4 highlight scoring.
3. `scripts/03_build_timeline.py` — Chronological 3-Act timeline builder with 173/173 coverage assertion.
4. `scripts/04_render_gfx_cards.mjs` — Renders Intro, Month cards, and Outro from `recap-scene/index.html` via `explainer-video`.
5. `scripts/05_render_photo_segments.py` — Renders all photo segments (single, Bento, flash-cut, Polaroid spread, diptych).
6. `scripts/06_render_video_segments.py` — Mutes, smart-frames, grades, and stamps all MP4 video highlights.
7. `scripts/07_assemble_and_master.py` — Batched hierarchical `xfade` assembly, post-`xfade` clock-tick SFX synthesis, 2-Act music crossfade, 2-pass `-14 LUFS` mastering, and final mux.
8. `scripts/08_make_previews.py` — Extracts 12 representative frames and builds bright studio contact sheets.

## Reusable Antigravity Skill
This workflow is packaged as a reusable skill at [`.agents/skills/personal-video-recap/SKILL.md`](./.agents/skills/personal-video-recap/SKILL.md) (with mandatory live online trend research on every run before designing):
- `references/visual-trends-checklist.md` — Search templates, modern bright aesthetic standards, anti-patterns, and verified Google Fonts.
- `references/audio-and-pitfalls.md` — Phone-ready SFX synthesis, Archive.org CC music discovery, `-14.0 LUFS` + limiter mastering, and 10 production pitfalls.

