---
name: personal-video-recap
description: Dựng video recap cá nhân hiện đại (tổng kết năm, chuyến đi, photo dump) chuẩn 1080p 9:16 hoặc 16:9 kết hợp Hybrid explainer-video + ffmpeg từ thư viện ảnh/video thật (Google Drive, GitHub hoặc upload chat), kèm bước BẮT BUỘC lên mạng tìm hiểu xu hướng thiết kế recap mới nhất trước khi dựng, phân khung thông minh giữ trọn mặt người, nhạc nền CC 2 chặng chuyển mượt, hiệu ứng tíc tắc đồng hồ/Foley đồng bộ từng khung hình (-14.0 LUFS), bảng preview duyệt trước và xuất bản riêng tư lên Google Drive. Kích hoạt khi người dùng muốn làm video recap cá nhân, tổng kết năm/tháng/chuyến đi, hoặc ghép ảnh và video kỷ niệm thành Reels/TikTok/Shorts/YouTube.
---
# Personal Video Recap — Quy trình Hybrid Hiện đại (`explainer-video` + `ffmpeg`)

Skill này đóng gói quy trình hoàn chỉnh từ **nghiên cứu xu hướng recap trực tuyến mới nhất** → tải & chuẩn hóa 100% ảnh/video thật → dựng 3 hồi cảm xúc (`sôi động → dịu dần`) bằng `explainer-video` (HTML5 Canvas thẻ đồ họa) + `ffmpeg`/OpenCV/Pillow/SciPy → đồng bộ nhạc nền 2 chặng & hiệu ứng tíc tắc `-14.0 LUFS` → kiểm tra preview trực quan → giao file riêng tư trên Google Drive & push mã nguồn sạch lên GitHub.

> [!IMPORTANT]
> **BẮT BUỘC trước khi thiết kế:** Không bao giờ dùng lại giao diện truyền hình tối/cũ một cách máy móc. Luôn thực hiện **Bước 0** (tìm kiếm xu hướng video recap hiện hành trên mạng) trước khi đề xuất phong cách, bảng màu, font chữ hoặc viết code dựng hình.

---

## Bước 0 (BẮT BUỘC): Lên mạng tìm hiểu xu hướng video recap mới nhất

Trước khi chốt concept hoặc viết bất kỳ dòng code giao diện nào, **phải gọi `google_search`** với các mẫu truy vấn trong [references/visual-trends-checklist.md](./references/visual-trends-checklist.md) (thay `<NAM>` bằng năm hiện tại hoặc năm của bộ ảnh):

1. Khảo sát 3 mảng chính trên **Instagram Reels, TikTok, CapCut, VN Video Editor, Apple Photos Memories & YouTube Shorts**:
   - Bố cục mở đầu, thẻ tháng và chuyển cảnh đang thịnh hành.
   - Bảng màu chủ đạo (mặc định ưu tiên **sáng, thoáng, tươi tắn** theo gu hiện đại như *Liquid Glass*, *Daylight Editorial*, pastel aurora mesh — trừ khi người dùng chủ động yêu cầu dark/retro/VHS).
   - Cặp font hiện đại (VD: *editorial italic serif* × *clean geometric sans*, tải static TTF từ `google/fonts`).
2. Đối chiếu nhanh **Anti-Patterns** trong [references/visual-trends-checklist.md](./references/visual-trends-checklist.md) để loại bỏ sạch các yếu tố lỗi thời (đường kẻ, khung ngắm máy quay, ô lưới, sọc chéo, thanh timeline dưới đáy, hộp đen chấm đỏ, chữ phụ thừa).
3. Tóm tắt ngắn 3–4 gạch đầu dòng xu hướng vừa tìm được khi đề xuất bản thiết kế cho người dùng.

---

## Bước 1: Chốt yêu cầu nhanh & Lấy đủ 100% tư liệu

### 1.1. Phỏng vấn ngắn (dùng `ask_question`, chia 1–2 vòng gọn)
Chỉ hỏi các nhánh chưa rõ:
- **Tỷ lệ khung hình:** `9:16` (`1080×1920`, Reels/TikTok/Shorts) hay `16:9` (`1920×1080`, YouTube).
- **Chọn lọc tư liệu & độ dài:** lọc highlight ngắn (`30–60s`) hay dùng **toàn bộ** file (độ dài tự giãn).
- **Mạch kể & ngôn ngữ chữ:** thuần dòng thời gian (`JAN → DEC` / theo ngày chuyến đi) hay theo cảm xúc; tiếng Anh hay tiếng Việt; câu mở/kết và có ghi tên riêng không.
- **Xử lý ảnh/video ngang trong khung dọc `9:16`:** mặc định tự động thông minh (nền kính mờ sáng cho ảnh người/screenshot, full-bleed pan ngang cho phong cảnh).
- **Âm thanh gốc clip `.mp4` & SFX:** tắt 100% tiếng gốc clip hay giữ nhỏ ở đoạn cuối; chọn tông nhạc 2 chặng (VD: sôi động đầu → Lo-fi/Ambient cuối) và hiệu ứng chuyển ảnh (tíc tắc đồng hồ tua nhanh / shutter / paper flip).
- **Cổng duyệt trước khi xuất bản:** mặc định render preview gửi người dùng duyệt xong mới đẩy code / giao file cuối.

### 1.2. Đọc & tải toàn bộ file (đặc biệt khi Google Drive có `> 50` file)
- Nếu dùng thư mục Google Drive công khai có thể có **trên 50 file** và token `gdrive` chỉ có scope `drive.file` (trả về `[]` khi `readonly ls`):
  - Dùng Playwright (`headless=True`) **cuộn tăng dần** (bước `~700px`) kết hợp bắt response XHR để lấy **100% ID + tên file** (không bao giờ chỉ parse HTML tĩnh vì Drive chỉ nhúng 50 file đầu).
  - Tải song song (6–8 luồng) qua `https://drive.usercontent.google.com/download?id=<id>&export=download&confirm=t` (fallback `https://drive.google.com/uc?export=download&confirm=t&id=<id>`).
  - Kiểm tra mọi file tải về: khác rỗng, không phải HTML, ảnh mở được bằng Pillow (sau khi tắt giới hạn pixel cho ảnh 200MP), video có stream hình + `duration > 0` qua `ffprobe`, ảnh `.dng` kiểm tra TIFF magic bytes.

---

## Bước 2: Chuẩn hóa, xếp thời gian thực & phân khung thông minh

Tạo thư mục dự án sạch (`manifest/`, `assets/fonts/`, `assets/thumbs/`, `recap-scene/`, `scripts/`, `work/`, `out/`) và thêm `work/`, `out/`, `assets/thumbs/`, `*.mp4`, `*.wav`, `*.mp3`, `*.dng` vào `.gitignore` ngay từ đầu.

1. **Xử lý ảnh an toàn:**
   - Đặt `Image.MAX_IMAGE_PIXELS = None` (tránh lỗi `DecompressionBombError` với ảnh camera 150–200MP).
   - Ảnh `.dng` RAW: giải mã bằng `dcraw -e` (fallback `dcraw -c -w`) sang JPEG trước.
   - **Luôn gọi `ImageOps.exif_transpose(im)`** TRƯỚC khi đọc `(width, height)` hoặc lưu proxy JPEG (`work/photos_norm/`, cạnh dài tối đa `1920px`).
2. **Thứ tự thời gian thực (`UTC+7` hoặc múi giờ người dùng):**
   - Ưu tiên: `EXIF DateTimeOriginal` → `ffprobe creation_time` (đổi về múi giờ địa phương) → regex tên file (`YYYYMMDD_HHMMSS`, `IMG_UPLOAD_*`, `lv_0_*`, `Screenshot_*`) → Unix timestamp 13 chữ số (ms) → ghi log rõ nếu file xuất từ MXH thiếu metadata.
   - **Tuyệt đối không** sắp xếp theo tên chữ cái.
3. **Phân khung thông minh (`portrait_bleed` / `framed_blur` / `pan_bleed`):**
   - Dọc/vuông (`H >= W` hoặc `W/H <= 1.05`): `portrait_bleed` (full-bleed kèm Ken Burns nhẹ).
   - Ngang (`W/H > 1.05`) là `Screenshot_*` **hoặc** có khuôn mặt/người (dùng `opencv-python-headless<5` với Haar frontal + alt2 + profile + HOG): `framed_blur` (nền mờ kính sáng nâng sáng + khung bo góc giữ trọn 100% mặt người).
   - Ngang không có người (phong cảnh): `pan_bleed` (cao kín khung `1920px`, pan ngang mượt).
4. **Chọn đoạn highlight cho `.mp4`:**
   - Chấm điểm 2 fps dựa trên độ nét Laplacian + độ phơi sáng hợp lý + chuyển động vừa phải (tránh rung 0.4s đầu/cuối nếu clip > 4.2s) để lưu `best_start_sec`.
   - Kiểm tra xem có clip nào cần clamp `best_start_sec + target_dur <= duration`.

---

## Bước 3: Dựng timeline 3 hồi & render Hybrid (`explainer-video` + `ffmpeg`)

1. **Timeline 3 hồi (căn đúng ranh giới thẻ tháng / chương):**
   - **Act 1 (~40% số file đầu — năng lượng cao):** gom ảnh chụp liên tiếp (`<= 180s`) thành **lưới Bento động (2/3/4 ô)** hoặc **flash-cut (`0.30–0.36s/ảnh`)**; ảnh đơn `0.56–0.62s`; clip `.mp4` `1.75s`; chuyển cảnh nhanh (`0.12s`).
   - **Act 2 (~30% giữa — dịu nhịp):** cụm ảnh thành **Polaroid spread** nền sáng kem không kẻ lưới (`1.7–2.2s`, xếp lệch để **không che mất nhãn ngày**); ảnh đơn `1.05–1.25s`; clip `.mp4` `2.50s`; chuyển cảnh `0.28s`.
   - **Act 3 (~30% cuối — ấm áp, lắng đọng):** cụm ảnh dọc thành **diptych** thoáng; ảnh đơn Ken Burns mượt `1.75–2.25s`; clip `.mp4` `2.90–3.60s`; hòa mờ `fade` (`0.50s`), sắc ấm nhẹ + grain hữu cơ siêu mịn.
   - Luôn có **assertion kiểm tra độ phủ 100%** (không sót file, không trùng ID). Chỉ tạo thẻ tháng cho những tháng thật sự có file.
2. **Thẻ đồ họa hiện đại (`recap-scene/index.html` trên `explainer-video`):**
   - Bootstrap `$HOME/.cache/doorlessai/explainer-video` nếu chưa có.
   - Tải bộ font hiện đại (theo Bước 0) lưu vào `assets/fonts/` và copy cùng `assets/thumbs/` vào `$EXPLAINER_ROOT/projects/<ten-du-an>/`.
   - Tích hợp **ảnh thật (hero photo thumbnails)** ngay trên thẻ Intro & mỗi thẻ tháng — thẻ tháng sáng thoáng, bo góc mềm, bóng đổ ánh sáng ban ngày, viền kính trắng, **0 đường kẻ / 0 thanh timeline / 0 chữ phụ rác**.
   - **Bắt buộc** `await Promise.all([document.fonts.ready, ...loadImages])` trước khi gọi `stage.start(...)` để `window.READY` không chụp sớm font dự phòng hoặc khung ảnh trống.
   - **Tăng tốc render thẻ bằng `seek2mp4` (khuyên dùng):** thêm `window.seek = (t) => stage.seekTo(t); window.ready = Promise.resolve();` trước `stage.start(...)`, rồi render qua `seek2mp4 --daemon --seek custom` kèm static HTTP server chạy **bất đồng bộ (`spawn`)** để tăng tốc **~3×–7×** (trên Linux 4 vCPU không GPU: Intro `3.8s` giảm từ `30.6s → 8.8–10.7s`, thẻ tháng `~3.5s`, hỗ trợ thêm `--subframes N` motion blur thật). Tự động fallback về Playwright của `explainer-video` nếu chưa cài `seek2mp4`.
   - **Cổng QA bắt buộc:** chạy `node "$EXPLAINER_ROOT/core/render/readcheck.mjs" projects/<ten-du-an> --aspect 9:16` (hoặc `both`) đến khi `"passed": true`, `issues: []`.
3. **Render đoạn ảnh & video song song (có resume cache):**
   - Đoạn ảnh (Python OpenCV/Pillow pipe `rgb24` → `ffmpeg -preset veryfast -crf 17`): dùng **nhãn ngày Liquid Glass trắng mờ** gọn (`Mar 01`), **không** scrim đen/chấm đỏ/vignette tối; cache bỏ qua file đã render hợp lệ để tự resume nếu chạm timeout 600s; dùng ngân hàng tile grain dựng sẵn (`GRAIN_BANK`).
   - Đoạn video (`.mp4`): tắt tiếng gốc (`-an`), áp bright frosted blur (`lutrgb` nâng sáng + viền kính trắng) cho `framed_blur`, grading sáng hiện đại và nhãn ngày đồng bộ font.
   - *Mẹo chạy nền:* kiểm tra tổng số segment khớp timeline; nếu bị ngắt timeout, xóa các file partial có `|dur - expected| > 0.15s` rồi chạy lại để resume nốt.

---

## Bước 4: Ghép `xfade` phân tầng, nhạc CC 2 chặng & SFX nổi rõ (`-14.0 LUFS`)

Chi tiết công thức tổng hợp âm thanh, mức gain đã kiểm chứng và bảng xử lý 10 lỗi thực tế nằm ở [references/audio-and-pitfalls.md](./references/audio-and-pitfalls.md):

1. **Ghép `xfade` theo batch nhỏ:**
   - Ghép từng tháng trước, sau đó mới nối `Intro → Các tháng → Outro`; nếu 1 nhóm có `> 10` clip, tự chia batch `<= 10` clip (`-preset veryfast -crf 16`) và **cache từng `month_XX.mp4`** để không bao giờ tràn bộ nhớ/timeout.
   - Ghi chính xác `segment_starts` và `total_dur` sau `xfade` vào `work/sfx_events_synced.json`.
2. **Nhạc nền 2 chặng không lời (Creative Commons — Internet Archive `jamendo-*`):**
   - Kiểm chứng cả 2 bài có spectral centroid tương phản (bài 1 sáng/năng động, bài 2 ấm/lo-fi/chill).
   - **Điểm chuyển nhạc (`music_pivot_t`)** đặt ở thẻ tháng gần **`50%` tổng thời lượng thực tế** (KHÔNG đặt ở ranh giới Act 1→2 nếu Act 1 cắt quá nhanh khiến nhạc bị lệch 25%/75%), crossfade đẳng năng lượng `5.0s` + lọc low-pass ấm mượt.
3. **SFX đồng bộ & nghe rõ trên loa điện thoại:**
   - Tổng hợp tiếng **tíc tắc đồng hồ cơ** `tick`/`tock` dày ấm (`55ms`, gõ gỗ `780/620 Hz`, peak `0.95`), `shutter`, `paper_flip`, `whoosh`, `sub_drop`, `chime`.
   - **Act 1:** tíc tắc khớp từng cú cắt/Bento pop (`gain 0.82`) + `shutter` + `whoosh`/`sub_drop` ở thẻ tháng. **Act 2:** giảm dần & chuyển sang `paper_flip`. **Act 3:** **`0` tiếng tíc tắc**, kết bằng `shutter` + `chime` nhẹ.
   - Nhân `sfx_bus * 1.45` + **micro-duck nhạc nền** ngắn (`0.78` cho tick/shutter, `0.62` cho whoosh/sub_drop), chuẩn hóa 2-pass `loudnorm=I=-14:TP=-2.0:LRA=9:linear=false` kèm `alimiter=limit=0.794:attack=1:release=40:level=disabled`.
   - Hỗ trợ cờ **`--audio-only`** để chỉnh to/nhỏ SFX trong ~1 phút mà không phải render hay ghép lại video (`-c:v copy`).

---

## Bước 5: Kiểm tra tự động, soi Preview & Xuất bản riêng tư

1. **Kiểm tra thông số (`ffprobe` & `ebur128`):**
   - Đúng `1080×1920` (hoặc `1920×1080`), `30/1` fps, `h264 yuv420p`, `aac 48000 Hz` stereo, lệch hình–tiếng `< 0.15s`.
   - `I` quanh **`-14.0 LUFS`** (`-15.0` đến `-13.0`), **True Peak `<= -1.0 dBFS`** (không rè/clip).
2. **Xuất & soi trực quan 2 bảng preview sáng (12 khung hình):**
   - Bao phủ: Intro, thẻ tháng Act 1, Bento burst, ảnh người `framed_blur`, video clip Act 1, thẻ tháng Act 2, Polaroid spread, phong cảnh `pan_bleed`, thẻ tháng Act 3, chân dung ấm, video clip Act 3, Outro.
   - Mở **cả 2 ảnh** bằng `view_file` để kiểm tra: không xoay ngược, không mất mặt, không chữ đè/cắt, **không lọt đường kẻ hay nền tối cũ**, font hiện đại hiển thị đúng.
   - Tạo artifact preview (`UserFacing: true`) gửi người dùng duyệt **TRƯỚC** khi đẩy GitHub / giao bản cuối.
3. **Giao video riêng tư & push code sạch:**
   - **Đẩy code pipeline lên GitHub** (kiểm tra `git status` chắc chắn `work/`, `out/`, `assets/thumbs/` đều bị ignore).
   - **Giao file MP4 lớn (`> 100 MB`):** ưu tiên tải thẳng lên Google Drive cá nhân ở chế độ **riêng tư** bằng `gdrive mutate upload <mp4> --mime-type "video/mp4" --json` (tránh lỗi `HTTP 401` của `uploads.github.com` khi tạo GitHub Release trong môi trường cloud proxy); khi remix/sửa sau, dùng `gdrive mutate update <FILE_ID> <mp4>` để giữ nguyên 1 link duy nhất.
   - Gắn file vào project (`attach_project_resource`) + tạo bookmark `.url.json` (`UserFacing: true`) và nhắc người dùng tắt chia sẻ công khai ở thư mục nguồn Google Drive sau khi xong.
