# ytweb — Web tải video YouTube

Trang web tải video YouTube bằng [yt-dlp], cùng kiểu với `moment_cutter` (Python stdlib `ThreadingHTTPServer`
+ `yt-dlp` + một trang `index.html`, hàng tải nền lưu `jobs.json`).

- Dán một / nhiều link (video, youtu.be, Shorts) hoặc link **danh sách phát** (`list=…`, kể cả
  `watch?v=…&list=…`) → tự đưa **tất cả** video vào hàng. Muốn chọn từng video: bấm **Xem trước**
- Tải **lần lượt từng video**, còn lại "Đang chờ #n" theo thứ tự (muốn song song: `YTWEB_WORKERS`); hàng chờ lưu ở
  `data/jobs.json` nên tắt server / tắt máy vẫn còn. Video đã tải xong (cùng chất lượng) thì bỏ qua
- Xem trước: tên, ảnh, thời lượng, kênh, độ phân giải cao nhất
- Chất lượng: tốt nhất (≤1080p), 720p, 480p, chỉ âm thanh M4A / MP3
- Tiến độ trực tiếp (%, tốc độ, thời gian còn lại), Huỷ / Tải lại / Xoá, xem ngay trong trình duyệt, **Lưu về máy**
- Tắt server giữa chừng: bật lại tự tải tiếp (nối file `.part`)
- YouTube chặn (429 / “not a bot”): cả hàng tạm dừng, bấm **▶ Tải tiếp**
- Tải file cookie trình duyệt (cookies.txt) lên khi YouTube đòi đăng nhập

## Khởi động bằng YtDownloader.exe (khuyên dùng)

Bấm đúp **`YtDownloader.exe`** (cạnh `run.ps1`) — cùng kiểu `MomentCutter.exe`:

- Tự mở Docker Desktop nếu chưa chạy (chưa cài thì hỏi mở trang tải)
- **▶ Mở server**: lần đầu tự build image (~600 MB, có thanh tiến độ + nút Huỷ), xong tự mở Chrome
- **⟳ Khởi động lại** (sau khi sửa code — code được mount, không cần build lại) / **■ Tắt server**
- Đang tải video mà tắt: hỏi trước; mở lại thì tự tải tiếp
- Thu nhỏ xuống khay hệ thống; menu khay có **Mở thư mục video** (`data\downloads`)

Build lại exe (sau khi sửa `launcher\YtDownloader.cs` hoặc logo):

```powershell
.\launcher\build.ps1                                   # csc có sẵn trong Windows, không cần cài gì
.venv\Scripts\python launcher\make_icon.py             # vẽ lại logo -> launcher\app.ico (cần pillow)
```

Lệnh tay tương đương: `.\run.ps1 start | stop | status | logs | serve | build | test`.

## Chạy bằng docker compose

```bash
docker compose up -d --build
```

Mở <http://localhost:8686>. File tải về và trạng thái nằm ở `./data`. Compose và `run.ps1` dùng chung image
`ytweb` và container `ytweb` nên không chạy chồng nhau.

Port **8686** được chọn để không trùng các dự án khác (3000, 3300, 5000, 5173, 5433, 6379, 7070, 8000, 8080,
8090, 8765, 11025, 15432, 18025). Đổi port: `YTWEB_PORT=9000 docker compose up -d`.

## Chạy trực tiếp

Cần Python 3.12+, `ffmpeg` (ghép hình + tiếng, đổi MP3) và Node.js 20+ (yt-dlp dùng làm JS runtime).

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      # Linux/macOS: .venv/bin/pip
.venv\Scripts\python -m ytweb --port 8686 --data data
```

| Tuỳ chọn     | Biến môi trường   | Mặc định    |
|--------------|-------------------|-------------|
| `--host`     | `YTWEB_HOST`      | `127.0.0.1` (Docker: `0.0.0.0`) |
| `--port`     | `YTWEB_PORT`      | `8686`      |
| `--data`     | `YTWEB_DATA`      | `data`      |
| `--workers`  | `YTWEB_WORKERS`   | `1` (tải lần lượt; số lớn hơn = tải song song) |

## Test

```bash
pip install pytest && python -m pytest -q tests
```

Trang không có đăng nhập: đừng mở port ra Internet. YouTube đổi cách chặn thường xuyên — lỗi tải thì
cập nhật yt-dlp (`docker compose build --no-cache`).

Chỉ tải video bạn sở hữu hoặc được phép tải; tôn trọng bản quyền và Điều khoản dịch vụ của YouTube.

[yt-dlp]: https://github.com/yt-dlp/yt-dlp

## Studio: tự làm video từ danh sách đề tài (econ-video)

Dây chuyền làm video giải thích kinh tế cho người lớn tuổi theo khuôn kênh 얄궂은 경제학 (đã phân
tích ở `data/analysis/report.html`). Thị trường: `ko` (Hàn, khuôn gốc) và `ja` (Nhật, bản chuyển
thể). Trong Claude Code, gõ: `làm video từ danh sách D:\...\list.md` (skill `econ-video`).

**Workflow** (`.claude/workflows/`, Claude Code tự nhận khi mở repo): `econ-video` làm trọn một
video rồi dừng chờ duyệt; `econ-assets` chỉ tìm/vẽ hình; `econ-render` chỉ dựng + soát + sửa.
Trong Claude Code: "chạy workflow econ-video cho 03-ko".

**Key (chỉ để trong `.env`, KHÔNG BAO GIỜ commit):**

| Biến | Dùng cho | Lấy ở đâu |
|---|---|---|
| `AI33_API_KEY` | giọng đọc AI (TTS) | https://ai33.pro (đăng nhập → API key) |
| `PIXABAY_API_KEY` | video + ảnh free license | https://pixabay.com/api/docs/ (đăng nhập, key hiện ngay trong trang) |
| `PEXELS_API_KEY` | video + ảnh free license | https://www.pexels.com/api/ (Get Started → tạo key) |

Openverse (ảnh) và YouTube Creative Commons (clip) không cần key.

Chưa có key ai33 thì video dựng với giọng thử (`--dry`, khoảng lặng đúng độ dài). Khi có key + giọng:
`studio voice-all` lồng tiếng thật cho MỌI video còn giọng thử cùng lúc (gửi hết task ai33 trước,
tải song song, task lỗi tự gửi lại một lần), rồi dựng lại từng video.

Giọng đọc quyết định độ dài video. Mỗi đoạn kịch bản là một file audio; mốc từng câu (chuyển hình +
phụ đề) được canh theo chỗ ngắt thật trong audio (`studio/align.py`: dò khoảng lặng, ghép theo độ
dài câu tỉ lệ số chữ + số dấu phẩy; có transcript ai33 thì dùng làm mốc). `studio tts` in số ranh
giới khớp chỗ ngắt. Đo độ chính xác: `tools/make_align_lines.ps1` (giọng Windows) rồi
`tools/eval_align.py` / `tools/eval_tts_pipeline.py` — hiện 864/864 ranh giới lệch ≤ 0,06 s
(cách chia theo chữ cũ: lệch tới 1,3 s ở đoạn dài).

Chống lộ key: `.env` nằm trong `.gitignore`; `tools/check_secrets.py` quét mọi file được track,
chạy trong test và trong hook trước commit. Sau khi clone, bật hook một lần:
`git config core.hooksPath tools/hooks`.

1. Sao chép `.env.example` → `.env`, điền `AI33_API_KEY`, chọn giọng bằng
   `.venv\Scripts\python -m studio voices --lang ko` (hoặc `ja`) rồi điền `STUDIO_VOICE_ID_KO` /
   `STUDIO_VOICE_ID_JA`. Điền `PEXELS_API_KEY` / `PIXABAY_API_KEY` (miễn phí) để dùng video và ảnh
   thật làm nền, sticker; thiếu key thì mọi hình được vẽ SVG. Kiểm: `python -m studio doctor`.
2. File danh sách: mỗi dòng một đề tài (.txt/.md/.docx). Dòng thụt vào hoặc `ghi chú:` ngay dưới =
   ghi chú cho đề tài đó; `[x]` = bỏ qua. Ngôn ngữ: dòng `lang: ja` áp cho các đề tài bên dưới,
   hoặc `[ja] đề tài` cho riêng một dòng; mặc định `ko` (đổi bằng `studio add file --lang ja`).
3. Đầu ra mỗi video: `data/upload/<slug>/` gồm `<slug>.mp4`, `<slug>.jpg` (thumbnail), `title.txt`,
   `description.txt`, `tags.txt`, `pinned_comment.txt`, `<slug>_script.txt` (lời đọc), `<slug>_script_vi.txt` (kịch bản + dịch tiếng Việt), `<slug>_kich_ban_goc.md` (kịch bản gốc), `upload.json`. Thư mục đánh số `01-ko`, `02-ko`, `09-ja`…

### Cài trên máy mới

Cần: Claude Code, Python 3.12, ffmpeg + ffprobe trong PATH, Google Chrome (hoặc Chromium của
Playwright). Skill và agent nằm sẵn trong `.claude/` của repo nên chỉ cần mở Claude Code tại thư mục này.

```
git clone <repo> v-claude && cd v-claude
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r requirements-studio.txt   # macOS/Linux: .venv/bin/pip
.venv\Scripts\python -m playwright install chromium                         # nếu máy không có Chrome
copy .env.example .env                                                       # rồi điền key + giọng đọc
.venv\Scripts\python -m studio doctor
.venv\Scripts\python -m pytest -q tests
```

Các khâu: `econ-researcher` (số liệu có nguồn) → `econ-scriptwriter` (kịch bản + tiêu đề/thumbnail) →
`econ-reviewer` (tự duyệt, kiểm nguồn, tối đa 3 vòng) → `econ-visual-director` (thẻ đồ hoạ từng câu)
→ `econ-footage` (video/ảnh free license từ Pexels, Pixabay, Openverse và video YouTube Creative Commons (CC BY); giấy phép ghi ở `licenses/`; mọi file tải về được lưu thêm vào kho chung `data/library/stock/` (tên `loại__chủ-đề__nguồn-mã`, chỉ mục SQLite `library.db`, chống trùng theo nguồn và theo sha256) để video sau tìm lại bằng `studio lib-search` / `lib-use`) và
`econ-illustrator` (vẽ SVG cho nhân vật và vật có chữ) → TTS ai33 → render (Playwright vẽ lớp thẻ trong suốt, ffmpeg ghép lên nền video). Mỗi khâu có cổng kiểm tra
cứng `python -m studio check`. Luật chung: `.claude/skills/econ-video/references/`; luật riêng từng
ngôn ngữ: `references/lang-ko.md`, `lang-ja.md`. Thêm thị trường mới = thêm một mục trong
`studio/langs.py` + `lang-<mã>.md` + bộ font trong `studio/templates/cards.css`.
