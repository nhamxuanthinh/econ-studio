# Kho hiệu ứng âm (SFX)

Âm do chủ kênh tự làm, nằm trong git để mọi máy render giống nhau. Dùng chung cho **mọi ngôn ngữ**
(ko, ja, ngôn ngữ thêm sau). `studio/sfx.py` gán âm theo loại thẻ / loại đoạn, không theo chữ.

Đã chuẩn hoá khi chép vào: mono 44.1 kHz, cắt khoảng lặng đầu/đuôi, đỉnh -3 dB. Lúc trộn,
`studio/sfx.py` tự đặt khoảnh khắc to nhất của mỗi âm thấp hơn độ lớn trung bình của giọng 12 dB.

| file | gốc | nghe như | luật tự gán |
|---|---|---|---|
| reveal.mp3 | 13 | lấp lánh đi lên từng bậc | thẻ `focus` (ưu tiên 1) |
| whoosh.mp3 | 5 | vút ngắn | vào đoạn `twist` (ưu tiên 1); thẻ `clip` mới |
| shimmer_up.mp3 | 14 | ngân trượt lên | câu cuối video (ưu tiên 1) |
| sparkle.mp3 | 12 | tink thuỷ tinh | câu đầu video |
| ding_up.mp3 | 7 | ding-ding lên quãng 4 | thẻ `term` |
| hmm.mp3 | 6 | bloop-bloop "hửm?" | thẻ `question`; thẻ `big` có `?`/`？` |
| success.mp3 | 9 | rải hợp âm đi lên | câu đầu đoạn `tips` |
| ding.mp3 | 8 | ding đơn | thẻ `big` ở câu đầu một đoạn (thứ nhất/thứ hai, hạng) |
| rise.mp3 | 11 | quét lên rất nhanh | thẻ số liệu có `↑` |
| pop.mp3 | 1 | tách | thẻ `checklist`; sticker/polaroid ở câu đầu một đoạn |
| plunk.mp3 | 10 | marimba ấm | nhân vật mới xuất hiện |
| blip.mp3 | 2 | bíp vui | chỉ dùng tay (beats.json) |
| sparkle_soft.mp3 | 3 | ting sáng ngắn | chỉ dùng tay |
| shimmer_soft.mp3 | 4 | ngân nhẹ | chỉ dùng tay |

Ưu tiên 2-3 phải cách âm trước ít nhất `MIN_GAP` (9 s): khoảng 3 âm/phút, 45-50 âm cho video 15 phút.
Xem trước: `python -m studio sfx <slug>` (sau bước `frames`).
Ghi đè một câu trong beats.json: `"sfx": "none"` | `"rise"` | `["whoosh", "reveal"]` (cách nhau 0.25 s).
Tắt cả video: package.json `"sfx": "none"`.

Còn thiếu âm cho tin xấu (giá sụt, đóng cửa, dấu ✕, cảnh báo). Thêm file mới vào đây là dùng tay được ngay.
Muốn tự gán thì thêm luật trong `studio/sfx.py`.
