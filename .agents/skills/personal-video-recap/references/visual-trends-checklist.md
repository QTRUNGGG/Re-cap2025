# Visual Trends Research Checklist & Modern Design Bar

> **Nguyên tắc vàng:** Video recap cá nhân phải mang hơi thở của **năm hiện tại** — không mặc định bê nguyên style dark-mode/viewfinder/TV broadcast cũ. Luôn tìm hiểu xu hướng mới nhất trên mạng trước khi đề xuất thiết kế.

## 1. Bộ truy vấn `google_search` bắt buộc (Bước 0)

Thay `<NAM>` bằng năm hiện tại (hoặc năm của bộ ảnh recap, VD: `2026`, `2027`):

1. `<NAM> year recap reels tiktok aesthetic trend capcut template design`
2. `modern minimal bright photo dump year in review reels typography layout aesthetic <NAM>`
3. `apple liquid glass bento bright clean editorial video recap trend <NAM>`
4. `instagram reels photo recap pastel gradient glassmorphism typography trend <NAM>`

Nếu làm recap **chuyến đi / sự kiện** thay vì tổng kết năm, đổi từ khóa `"year recap"` thành `"travel recap"` / `"trip recap"` / `"event recap"`.

### Điểm cần rút ra sau khi đọc kết quả tìm kiếm
- **Chất liệu & nền đang thịnh hành:** VD *Liquid Glass* kính mờ sáng (iOS 26+), gradient pastel aura chuyển mềm theo mùa, nền sáng sạch (*Daylight Editorial* / *Alabaster* / *Warm Ivory*).
- **Kiểu bố cục ảnh:** ảnh thật làm hero card nổi bật trên Intro & thẻ tháng, Bento bo góc lớn, Polaroid xếp thoáng nền trắng/kem, full-bleed dọc không viền.
- **Cặp font hiện đại:** 1 font serif nghiêng mềm mại (cảm xúc/editorial) + 1 font geometric sans sạch/đậm (tiêu đề năm, số, ngày tháng).
- **Nhịp cắt & chuyển cảnh hợp trend:** đầu nhanh giàu năng lượng (Bento pop / beat snap / whip zoom), cuối chậm nhiều khoảng thở (smooth dissolve / slow Ken Burns).

---

## 2. Chuẩn thẩm mỹ sáng hiện đại (tham khảo chuẩn 2026)

| Thành phần | Nên làm | Tránh (Lỗi thời / "truyền hình thập niên trước") |
| :--- | :--- | :--- |
| **Nền thẻ Intro / Tháng / Outro** | Nền sáng ngọc/kem (`#FAFBFF`, `#FFFDF9`) phối 4 orb `radialGradient` pastel trôi chậm theo mùa | Nền đen/tím than/nâu đặc tối tăm, starburst tia mặt trời, sọc chéo retro |
| **Đường kẻ & Chrome UI** | **Tối giản 0 đường kẻ**, tạo chiều sâu bằng bóng đổ mềm ánh sáng ban ngày & viền kính trắng | Góc ngắm máy quay (viewfinder brackets), vạch răng cưa phim, lưới kẻ ô, gạch ngang divider, thanh timeline/progress bar dưới đáy |
| **Hero Media trên thẻ chương** | 4 ảnh kỷ niệm bo góc (`r=30–32px`) nổi ở Intro; 1 hero photo bo góc (`r=38px`) từ chính tháng đó ở thẻ tháng | Thẻ toàn chữ trống trải, watermark số khổng lồ mờ sau chữ |
| **Nhãn ngày (Date Pill)** | Capsule **Liquid Glass trắng mờ** (`rgba(255,255,255,0.80)`, bo tròn `999`, chữ tối `#111827`, ngắn gọn `Mar 01`) | Hộp đen chữ mono, chấm đỏ REC, dải gradient đen đầu màn hình, nhãn thừa (`CHAPTER 03`, `BURST · 4 SHOTS`, `FAST FORWARD ▸▸`, `19 MOMENTS CAPTURED`) |
| **Ảnh/Video ngang có người (`framed_blur`)** | Nền mờ **kính sáng** (blur cover rồi trộn ~38% trắng ngọc: `bg * 0.62 + veil * 0.38`) + khung bo góc giữ trọn mặt | Làm tối nền xuống 35% tạo cảm giác u ám, hoặc crop cắt mất mặt hai bên |
| **Color Grading 3 hồi** | Tươi sáng tự nhiên suốt 3 hồi: Act 1 rực rõ ban ngày, Act 2 trung tính sáng, Act 3 nắng ấm nhẹ + grain siêu mịn (`sigma=2.0`) | Vignette đen 4 góc, kéo màu nâu đục / tối gắt |
| **Kết thúc (Outro)** | Nền bình minh sáng ngọc/đào/vàng nhạt + bokeh pastel mờ, fade mượt về trắng ngọc ấm (`#FFFDF9`) | Màn đen + chữ vàng tối kiểu phim tư liệu cũ |
| **Bảng Preview QA** | Nền sáng studio (`#F4F5F7`), thumbnail bo góc, nhãn `Poppins` gọn | Nền đen đặc kiểu contact sheet cũ |

---

## 3. Nguồn Google Fonts static TTF (verify trước khi tải)

Ưu tiên dùng static `.ttf` tải thẳng từ `raw.githubusercontent.com/google/fonts/main/ofl/` (tương thích hoàn hảo cả **Chromium `@font-face`**, **Pillow `ImageFont.truetype()`**, và **`ffmpeg drawtext`**):

- **Sans hiện đại (`Poppins`):**
  - `poppins/Poppins-Medium.ttf`
  - `poppins/Poppins-SemiBold.ttf`
  - `poppins/Poppins-Bold.ttf`
  - `poppins/Poppins-ExtraBold.ttf`
- **Serif editorial (`Instrument Serif`):**
  - `instrumentserif/InstrumentSerif-Regular.ttf`
  - `instrumentserif/InstrumentSerif-Italic.ttf`

> Lưu ý: Một số font như `Plus Jakarta Sans` hay `Inter` chỉ có variable font `[wght].ttf` trên nhánh chính GitHub (thư mục `static/` trả về `404`). Luôn kiểm tra HTTP `200` và test mở bằng `PIL.ImageFont.truetype()` trước khi render.

### Quy tắc preload font & ảnh trong `explainer-video`
- Đăng ký `@font-face` bằng đường dẫn cục bộ `./fonts/*.ttf` (không gọi CDN Google Fonts khi capture).
- Gọi `await Promise.all([document.fonts.ready, ...loadThumbs()])` **trước** `stage.start(...)` để `window.READY` chỉ bật sau khi font và ảnh đã sẵn sàng 100%.
- Sau khi sửa layout thẻ đồ họa, luôn chạy `readcheck.mjs --aspect 9:16` (kiểm tra `passed: true`, `issues: []`, `minPixelStd`, `maxMotionDiff`).
