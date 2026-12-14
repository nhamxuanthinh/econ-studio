# econ-studio — tự làm video giải thích kinh tế từ danh sách đề tài

Dây chuyền làm video YouTube (skill `econ-video`) cho người lớn tuổi, bằng tiếng Hàn và tiếng Nhật.

## Phân tích video mẫu: chỉ cần link

```
.venv\Scripts\python tools\analyze_extract.py https://www.youtube.com/watch?v=XXXX [link khác ...]
.venv\Scripts\python tools\build_report.py          # gộp mọi bản phân tích -> data/analysis/report.html
```

Mỗi link: tải metadata, bình luận, phụ đề, thumbnail và một bản 480p vào `data/ref/` (chỉ để cắt khung
hình phân tích, không dùng trong video), rồi ghi `data/analysis/<id>/` (stats, transcript, sheet khung hình,
hook). Trong Claude Code chỉ cần dán link và nói muốn học gì từ video đó.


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
git clone <repo> econ-studio && cd econ-studio
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt                              # macOS/Linux: .venv/bin/pip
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

## Ngách nấu ăn (cook-video)

Video mẹo nấu ăn tiếng Hàn cho người 50–70+, theo khuôn kênh 오천년의 지혜 (phân tích ở
`data/analysis/channel-cooking.md`): "đừng làm X nữa, làm '이것'", mỗi video một món, 6–10 phút.
Dùng chung toàn bộ máy của econ (hàng đợi, giọng ai33, canh câu, dựng, kho stock); ngách được ghi
trong `brief.json` → `"niche": "cook"` và mọi `studio check` / `produce` tự đổi sang luật nấu ăn (`studio/cook.py`).

```
.venv\Scripts\python -m studio add de-tai.txt                  # tự nhận ngách từng đề tài, in "(đoán)"
.venv\Scripts\python -m studio set-niche 17-ko cook             # sửa khi nhận sai
```
Danh sách được trộn đề tài kinh tế và nấu ăn: `studio add` tự nhận ngách từ chữ của đề tài (tên món, 끓이는 법,
찌개… → nấu ăn; có chữ giá, 경제, 금리, công ty… → kinh tế, nên "김치 가격이 오른 이유" vẫn là kinh tế). Claude soát lại
từng đề tài trước khi làm. Đề tài không thuộc ngách nào (thú cưng, trồng cây, sức khoẻ…), hoặc tiền đề có thể không đúng ở
Hàn/Nhật, thì Claude **không đưa vào hàng đợi** mà hỏi lại: đưa sẵn vài góc để chọn (làm kinh tế theo góc…, làm nấu ăn…,
bỏ), hoặc xin bạn mô tả ngắn (video giải thích gì, cho ai, nước nào, người xem rút ra gì). Góc đã chọn được ghi
thành ghi chú `> góc: …` dưới đề tài để agent nghiên cứu bám theo. Muốn ép: `--niche cook|econ`, dòng `niche: cook`, hoặc gắn `[cook]` / `[econ]` trước một đề tài.
Trong Claude Code: "chạy workflow cook-video cho 17-ko" (hoặc "làm video nấu ăn từ danh sách này").

- **Khác econ:** `recipe.json` (công thức lấy từ ít nhất 2 nguồn tin cậy, có quy đổi đời thường, dấu hiệu nhìn
  bằng mắt, câu an toàn thực phẩm có nguồn chính thức) thay cho `facts.json`; mọi con số đọc ra hoặc hiện trên thẻ
  phải có trong `recipe.json`; nền là **clip nấu ăn thật, nét, phủ kín khung** (không làm mờ/tối); thẻ nhỏ ở góc
  (`step`, `mark` ✕/○, `xo`, `meter`, `badge` +1/!, `num`); thumbnail 3–4 dòng chữ màu, `[từ]` trên băng đỏ;
  mô tả và bình luận ghim là công thức dạng checklist, sinh tự động từ `recipe.json`.
- **Không tự quay** (chủ kênh chọn 2026-12-15): clip lấy từ kho chung, Pexels, Pixabay, YouTube CC BY.
  Nên có `PEXELS_API_KEY` / `PIXABAY_API_KEY`.
- **Agent:** `cook-recipe`, `cook-scriptwriter`, `cook-reviewer`, `cook-visual-director`; tìm clip vẫn là
  `econ-footage` (tự đọc luật hình nấu ăn khi `niche` là cook). Workflow: `cook-video`. Sách luật:
  `.claude/skills/cook-video/references/`.
- **Tên kênh, giọng riêng** (tuỳ chọn, `.env`): `STUDIO_CHANNEL_NAME_COOK_KO`, `STUDIO_VOICE_ID_COOK_KO`
  (bỏ trống giọng thì dùng `STUDIO_VOICE_ID_KO`; tên kênh mặc định "살림 한 수", không mượn tên kênh kinh tế).

## Nhạc nền (nhẹ, chỉ đi kèm giọng đọc)

1. Mở YouTube Studio > **Thư viện âm thanh**, lọc *Tâm trạng: Bình tĩnh / Vui vẻ nhẹ*, *Thể loại: Ambient, Classical, Piano*;
   nên chọn bài **không cần ghi nguồn**. Tải 6-10 bài, thả vào `data/music/`.
2. Bài nào trang ghi "cần ghi nguồn": tạo `data/music/<tên bài>.txt`, dòng đầu là câu ghi nguồn, nó tự vào mô tả video.
3. `studio music` xem máy chấm điểm "êm" (ít nhịp dồn, âm trầm, âm lượng đều). Mỗi video dùng nửa êm nhất của kho,
   xoay vòng theo video, nối các bài bằng crossfade.
4. Khi dựng: nhạc thấp hơn giọng ~24 dB, tự hạ thêm lúc có tiếng nói, fade-in đầu, fade-out cuối.
   `package.json` `"music": "none"` để tắt cho một video, hoặc `"music": "<tên file>"` để chọn tay.

## Cài trên máy mới (một lệnh)

```powershell
git clone https://github.com/nhamxuanthinh/econ-studio.git
cd econ-studio
powershell -ExecutionPolicy Bypass -File setup.ps1        # Windows (macOS/Linux: ./setup.sh)
```

`tools/setup.py` kiểm tra từng thứ, thiếu thì tự cài (chạy lại bao nhiêu lần cũng được):
Python 3.11+, Git, ffmpeg/ffprobe, Node.js (winget / brew), `.venv` + thư viện, trình duyệt Playwright,
`.env` (tạo từ mẫu, báo khoá nào chưa điền), git hook chặn lộ khoá, nhạc nền, CapCut desktop,
**CapCut MCP** (VectCutAPI, ghim bản đã kiểm tra mã, tải vào `vendor/`, chỉ lưu nháp trên máy) và đăng ký vào
Claude Code với tên `capcut`, cuối cùng chạy `studio doctor`.

- `--check`: chỉ kiểm tra, không cài gì. `--no-capcut`: bỏ qua phần CapCut.
- Khoá API trong `.env` không tự có được: chép `.env` từ máy cũ (không bao giờ đưa lên git).
- Cài CapCut MCP xong: khởi động lại Claude Code để thấy các công cụ `capcut`.
