# Audio Engineering Recipe & Battle-Tested Pitfalls

## 1. Tìm & kiểm chứng nhạc nền Creative Commons 2 chặng (Internet Archive / Jamendo)

Khi người dùng không gửi nhạc riêng, truy vấn API công khai của Internet Archive:
- `https://archive.org/advancedsearch.php?q=identifier:jamendo-*+AND+(upbeat+OR+electronic+OR+future)+AND+mediatype:audio&output=json`
- `https://archive.org/advancedsearch.php?q=identifier:jamendo-*+AND+(lofi+OR+piano+OR+ambient)+AND+mediatype:audio&output=json`

Kiểm chứng trước khi trộn:
1. Tải Metadata `/metadata/<id>` để xem tên bài, license CC, tên file `.mp3` và thời lượng (ưu tiên bài dài >= nửa thời lượng video để khỏi lặp seam).
2. Đo **spectral centroid** (bằng NumPy FFT trên 10s giữa bài) để đảm bảo tương phản rõ rệt:
   - Chặng 1 (sôi động, hiện đại): centroid cao sáng (~`2000–3000 Hz`).
   - Chặng 2 (ấm áp, lắng đọng): centroid thấp dịu (~`800–1300 Hz`).
3. **Điểm chuyển nhạc (`music_pivot_t`):** luôn chọn thẻ tháng gần **`50%` tổng thời lượng video thực tế** (VD: nếu Act 1 dồn 71 file trong `42s`, Act 2 `48s`, Act 3 `78s` thì chuyển nhạc ở đầu Act 3 ~`91s` để hai bài chia đều ~54% / 46% thay vì 25% / 75%). Crossfade đẳng năng lượng `5.0s` kết hợp bộ lọc low-pass ấm (`6200 Hz`) trên phần đuôi bài 1.
4. **Ghi credit CC** rõ ràng trong `README.md` (tên nghệ sĩ, tên bài, mã Jamendo, giấy phép CC).

---

## 2. Công thức SFX nổi rõ trên loa điện thoại (đã kiểm chứng `-14.0 LUFS` / `-1.2 dBFS`)

Các mốc tham số này giúp tiếng **tíc tắc đồng hồ tua nhanh** và hiệu ứng chuyển ảnh cắt sắc qua nhạc nền kể cả trên loa ngoài điện thoại mà không chói/vỡ tiếng:

### 2.1. Tổng hợp tiếng đồng hồ cơ `tick` / `tock` (`48 kHz` Stereo)
- Thời lượng: **`0.055s`** (đủ thân âm để không bị lọt mất trên loa nhỏ).
- **TICK:** bandpass `1850–3100 Hz` (`exp(-t*115) * 1.25`) + snap `4200–7000 Hz` (`exp(-t*280) * 0.85`) + gõ gỗ **`780 Hz`** (`exp(-t*145) * 0.55`) + ping `2280 Hz` (`exp(-t*220) * 0.36`). Pan nhẹ `-0.14`.
- **TOCK:** bandpass `1350–2350 Hz` (`exp(-t*115) * 1.22`) + snap `3100–5200 Hz` (`exp(-t*280) * 0.78`) + gõ gỗ **`620 Hz`** (`exp(-t*145) * 0.55`) + ping `1720 Hz` (`exp(-t*210) * 0.34`). Pan nhẹ `+0.14`.
- Attack `0.4 ms` chống click rác, chuẩn hóa biên độ đỉnh **`0.95`**.

### 2.2. Mức chuẩn hóa Foley & Gain theo 3 hồi
- **Normalized peaks:** `shutter=0.90`, `sub_drop=0.88`, `whoosh=0.85`, `chime=0.82`, `paper_flip=0.78`.
- **Intro:** `shutter=0.78` ở cú flip năm; chuỗi lead-in `tick`/`tock` ở `gain=0.76`.
- **Act 1:** `tick`/`tock` `0.82` (`0.68` trên clip video) khớp mọi cú cắt & Bento pop; `shutter=0.68` nhấn mỗi nhịp thứ 5 hoặc đầu flash-cut; thẻ tháng `whoosh=0.82` + `sub_drop=0.78`.
- **Act 2:** `tick`/`tock` giảm dần `0.60 → 0.24`; `paper_flip` giảm dần `0.68 → 0.42`; thẻ tháng `whoosh=0.62`.
- **Act 3:** **`0` tiếng tíc tắc**; thẻ tháng `paper_flip=0.38`; Outro `shutter=0.55` + `chime=0.78`.

### 2.3. Cân bằng Mix, Micro-Ducking & Mastering 2-Pass
- Cân RMS nhạc trước khi trộn: Track 1 **`0.145`**, Track 2 **`0.135`**.
- Hệ số bus SFX: **`sfx_bus * 1.45`**.
- **Micro-ducking trên `music_bus`** (làm mượt bằng moving average `12 ms`):
  - `whoosh` / `sub_drop`: hạ xuống **`0.62`** trong `[-30ms, +340ms]`.
  - `tick` / `tock` / `shutter`: hạ xuống **`0.78`** trong `[-5ms, +45ms]`.
- In báo cáo định lượng `SFX rms / peak | Music rms` theo từng Act trước khi master.
- **Chuẩn hóa 2-pass `loudnorm` + Limiter bảo vệ đỉnh AAC:**
  ```text
  loudnorm=I=-14:TP=-2.0:LRA=9:measured_I=...:linear=false,alimiter=limit=0.794:attack=1:release=40:level=disabled
  ```
  *(Dùng `linear=false` + `alimiter` tránh trường hợp peak AAC nhảy lên `+0.1 dBFS` khi SFX có transient mạnh.)*
- Luôn giữ cờ **`--audio-only`** trong script ghép nối để chỉnh âm lượng/đổi nhạc trong ~1 phút mà không cần render hay `xfade` lại video (`-c:v copy`).

---

## 3. Bảng xử lý 10 lỗi thực tế hay gặp (Pitfalls & Fixes)

| # | Triệu chứng / Bẫy | Nguyên nhân | Cách xử lý chuẩn |
| :-: | :--- | :--- | :--- |
| 1 | Google Drive chỉ trả về 50 file đầu | Trang HTML tĩnh của Drive chỉ nhúng 50 item; token `drive.file` trả `[]` với `readonly ls` | Dùng Playwright cuộn tăng dần (`~700px/step`) + bắt response XHR để gom đủ 100% ID |
| 2 | `PIL.Image.DecompressionBombError` | Ảnh camera Samsung/Flagship 150–200MP vượt ngưỡng mặc định Pillow | Thêm `Image.MAX_IMAGE_PIXELS = None` ở cả downloader và analyzer (chỉ với ảnh nguồn tin cậy của người dùng) |
| 3 | `cv2` báo thiếu `CascadeClassifier` / `HOGDescriptor` | `opencv-python-headless` bản `5.x` bỏ các API Haar/HOG cũ | Cài `pip install "opencv-python-headless<5"` |
| 4 | Ảnh dọc bị xoay ngang/ngược | Đọc `(W, H)` trước khi xử lý tag EXIF `orientation` | Luôn chạy `ImageOps.exif_transpose(im)` ngay khi mở ảnh gốc |
| 5 | Ảnh `.dng` RAW không mở được bằng Pillow | Định dạng RAW cảm biến | Giải mã qua `dcraw -e` (lấy JPEG nhúng) hoặc fallback `dcraw -c -w` |
| 6 | Thẻ HTML render ra font mặc định hoặc mất ảnh hero | `window.READY` bật trước khi font/ảnh load xong | `await Promise.all([document.fonts.ready, ...loadImages])` trước `stage.start(...)` |
| 7 | `ffmpeg xfade` lỗi hoặc quá chậm / timeout 600s | Chồng > 15–20 input 1080×1920 trong 1 lệnh `filter_complex` | Ghép theo từng tháng, chia batch `<= 10` clip, `-preset veryfast -crf 16`, cache từng `month_XX.mp4` & từng segment |
| 8 | Nhãn ngày trên Polaroid bị che khuất | Hai thẻ Polaroid xếp sát dọc đè lên góc dưới thẻ trên | Tăng khoảng cách dọc tâm 2 thẻ (`cy=585` và `cy=1275` trên canvas `1920px`) và xoay nhẹ trái/phải |
| 9 | `ebur128` báo `Peak: +0.1 dBFS` sau khi tăng SFX | `loudnorm linear=true` + transient gắt qua mã hóa AAC | Đặt `TP=-2.0`, `linear=false`, nối thêm `alimiter=limit=0.794:attack=1:release=40:level=disabled` |
| 10 | `gh release create` báo `HTTP 401` tại `uploads.github.com` | Proxy OAuth môi trường cloud chỉ swap token cho `github.com`/`api.github.com`, không cover `uploads.github.com` | Tải thẳng MP4 lên Google Drive cá nhân (riêng tư) qua `gdrive mutate upload --mime-type "video/mp4"`; cập nhật bản sửa bằng `gdrive mutate update <FILE_ID>` để giữ nguyên 1 link |
| 11 | `seek2mp4` báo `ERR_FAILED (-2)` khi trỏ vào `127.0.0.1` | Dùng `execFileSync` trong cùng tiến trình Node chạy `startStaticServer()` làm khóa event loop | Luôn gọi `seek2mp4` bằng **`spawn` bất đồng bộ** (hoặc chạy static server ở tiến trình riêng); chỉ dùng `seek2mp4` cho HTML nội bộ tin cậy vì nó tắt Chromium sandbox |
