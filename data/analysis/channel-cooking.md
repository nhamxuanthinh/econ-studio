# Phân tích kênh mẫu ngách nấu ăn: 오천년의 지혜 (@오천년지혜)

Nguồn: 6 video dài mới nhất (09–14/12/2026), tải bằng `tools/analyze_extract.py`, dữ liệu thô ở
`data/analysis/<id>/` (không commit). Kênh có 19,2 nghìn người đăng ký tại thời điểm tải.

## Kết luận chính

> **오천년의 지혜 là "nhà máy mẹo nấu ăn" cho người Hàn 50–70+, đăng mỗi ngày một video 8–11 phút.**
> Kênh dùng một khuôn kịch bản gần như giống hệt từng chữ, giọng đọc TTS và **toàn bộ hình là ảnh/clip AI
> siêu thực** (bếp trắng, đầu bếp áo trắng). Không có cảnh quay thật.

- **Công thức là "đừng làm X nữa, làm Y".** Mọi tiêu đề: `[món] 제발 [thói quen sai] 마세요! '이것/이렇게' [lợi ích cụ thể]`.
  Bí quyết luôn được giấu là **'이것'** (thứ có sẵn trong nhà) để giữ người xem đến giữa video.
- **Món canh/hầm quen thuộc thắng, món phụ thua.** 황태국 (40,5 nghìn lượt), 소고기무국 (31,9 nghìn), 김치찌개 (19,1 nghìn)
  so với 진미채 (725), 무생채 (1,4 nghìn), 미역국 (3,4 nghìn, mới đăng hôm nay nên chưa so được).
- **Nhịp hình rất dày:** cắt cảnh khoảng 4–6 giây, phụ đề đổi khoảng 1,5 giây; mỗi câu một cụm phụ đề to.
- **Điểm yếu:** gần như không ai bình luận (2–16 bình luận dù 20–40 nghìn lượt xem), thích/1.000 lượt xem
  thấp ở video thắng (3,6–6,0). Bình luận tiêu cực đáng chú ý: **"nói dài quá, chán, bấm không đề xuất kênh"**.
  Có người phản bác kỹ thuật ("dầu tía tô đun nóng bị ôi hoá").

## 1. Số liệu 6 video

| Ngày | Món | Phút | Lượt xem | Thích | BL | Thích/1k | Ký tự/phút | Cắt cảnh (giây) |
|---|---|---|---|---|---|---|---|---|
| 14/12 | 미역국 (canh rong biển không thịt) | 8,0 | 3.426 | 51 | 3 | 14,9 | 360 | 4,3 |
| 13/12 | 진미채 (mực khô bị cứng) | 9,5 | 725 | 8 | 2 | 11,0 | 365 | 5,8 |
| 12/12 | 무생채 (củ cải trộn bị ra nước) | 9,7 | 1.362 | 14 | 2 | 10,3 | 360 | 4,3 |
| 11/12 | 소고기무국 (canh bò củ cải) | 9,1 | 31.909 | 114 | 3 | 3,6 | 360 | 5,3 |
| 10/12 | 김치찌개 (kimchi chua) | 8,7 | 19.107 | 111 | 7 | 5,8 | 362 | 4,4 |
| 09/12 | 황태국 (canh cá minh thái khô) | 11,5 | 40.520 | 242 | 16 | 6,0 | 359 | 4,8 |

- **Giọng đọc TTS (suy luận):** tốc độ 359–365 ký tự/phút ở cả 6 video, độ to −16,4 đến −16,5 LUFS trùng khít,
  1–11 khoảng lặng dài hơn 0,6 giây. Phụ đề tự động có lỗi kiểu nhận giọng TTS ("5천년의 지혜").
- **Tần suất:** mỗi ngày một video. Thời lượng ổn định 8–11,5 phút.

## 2. Tiêu đề

`[món] + 제발/앞으로 + [thói quen phổ biến] + 마세요! + '이것/이렇게' + [kết quả cụ thể so với chuẩn đắt tiền] + 초간단 [món] 비법`

- **Lệnh cấm thói quen ai cũng làm:** "고기부터 참기름에 볶지 마세요", "소금부터 뿌리지 마세요", "맹물만 붓고 끓이지 마세요".
- **Bí quyết giấu bằng dấu nháy:** '이것' (một nguyên liệu có sẵn) hoặc '이렇게' (một cách làm).
- **So với chuẩn đắt tiền:** "사골처럼", "식당 맛", "해장국집보다", "비싼 소고기 살 필요 없어요".
- **Con số thời gian/lượng:** "30분 만에", "한 줌", "거품 한 번만".
- Tiêu đề dài (60–100 ký tự), nhồi nhiều lời hứa. Kết bằng "초간단 … 비법" / "살림 비법".

## 3. Thumbnail

- **Ảnh AI siêu thực** món đã xong, hơi nước bốc, tay đầu bếp cầm muôi/đũa, chiếm nửa phải.
- **4 dòng chữ to bên trái**, mỗi dòng một màu: vàng (tên món) → xanh lá/hồng (thói quen sai) →
  **'이것'/'이렇게' trên băng đỏ hoặc chữ đỏ** → dòng kết quả xanh cyan/xanh lá + "!!".
- Viền chữ đen dày; có video thêm khung viền hồng toàn ảnh.
- Chữ trên thumbnail là **bản rút gọn của tiêu đề**, không bổ sung ý mới (khác kênh kinh tế).

## 4. Hook (60 giây đầu, khoảng 37–44 lần đổi phụ đề)

1. **Câu 1 nhắc lại tiêu đề:** "[món] [thói quen] 말고 '이것' 하나면 [kết quả]".
2. **Lệnh cấm + trách nhẹ:** "제발 … 마세요. 여러분 스스로 비싼 [nguyên liệu]를 [kết cục xấu]로 만들고 계신 겁니다."
3. **Gọi hành động ngay:** "지금 당장 [냉장고/찬장/냉동실] 열어서 … 한번 확인해 보세요."
4. **Nỗi khổ chung:** chuyện ai cũng gặp (canh đục, dưa ra nước, kimchi chua).
5. **Lời thú nhận "저도 살림하면서…"**: người kể từng thử cách sai, kết quả tệ, "그냥 버릴 수도 없었습니다".
6. **Lời hứa:** "그래서 오늘은 저처럼 고민 많으셨던 분들을 위해 … 초간단 비법을 준비했습니다."
7. **Lý do xem đến cuối:** "특히 오늘 영상을 끝까지 보셔야 하는 이유가 있습니다" + hé lộ phần thưởng phụ ở cuối video.
8. **Kêu gọi đăng ký sớm** (khoảng 01:00): "본격적으로 알려드리기 전에 구독이랑 좋아요…" + nhờ chia sẻ.

Hình hook: đầu bếp AI nói với camera 1–2 khung đầu, rồi cảnh làm sai (✕ đỏ), cảnh nguyên liệu trong tủ,
cảnh thành phẩm "30분" chữ vàng to.

## 5. Khung kịch bản (theo % thời lượng)

| % | Khối | Nội dung |
|---|---|---|
| 0–12% | Hook | như mục 4 |
| 12–20% | **Vì sao cách cũ hỏng** | giải thích cơ chế đơn giản (dầu tan vào nước làm đục; muối rút nước…) |
| 20–25% | Thói quen sai thứ hai | "무심코 하다 망치는 습관" |
| ~25–35% | **Lộ '이것'** | bí quyết được nói ra ở khoảng 1/3 video, kèm lý do |
| 35–80% | **Các bước làm, đánh số** | "첫 번째… 두 번째… 세 번째…": lượng cụ thể (g, ml, 숟갈, quy đổi đời thường: "큰 생수병 4분의 3", "종이컵 8컵"), thời gian, dấu hiệu nhìn bằng mắt ("무가 반쯤 비쳐 보이면") |
| giữa | **Phản bác lời đồn** | "어떤 분들은 … 하시는데요" → sửa lại |
| 80–90% | **Mẹo phụ / trường hợp đặc biệt** | nấu nhiều ăn dần, nhà chỉ 2 người (chia đôi lượng), thay nguyên liệu, khi nào phải bỏ |
| 90–95% | **Tóm 3 điều** | "오늘 딱 세 가지만 기억하세요. 첫째… 둘째… 셋째…" hoặc 2–4 lưu ý |
| 95–100% | **Kết cố định** | "어떠세요? …" → "오늘 당장 … 딱 한 번만 시험 삼아" → "아, 그동안 내가 왜 … 싶으실 겁니다" → nhờ chia sẻ ("최고의 선물") → **bình luận một từ** ("댓글창에 '황태'라고 딱 두 글자만") → cảm ơn |

**Kết gần như giống hệt từng chữ ở 4/6 video.** Đây là template cứng, chỉ thay tên món và từ khoá bình luận.

## 6. Giọng kể

- 합니다체 + 해요체 lẫn, kính ngữ với người xem ("하시는 분들", "드시는 댁").
- Người kể là **người nội trợ lâu năm** ("저도 살림하면서…"), không phải đầu bếp chuyên nghiệp, dù hình là đầu bếp áo trắng.
- Từ gợi cảm giác: 달달 볶다, 팔팔, 뽀얗게, 부들부들, 아삭, 시어 꼬부라진, 흥건하게.
- Lượng luôn có **quy đổi đời thường** bên cạnh số: g/ml → 숟갈, 종이컵, 생수병, "중간 크기 무 3분의 1 토막".
- **Lặp nhiều:** cùng một ý ("볶지 마세요") được nói 5–8 lần. Một bình luận phàn nàn đúng điểm này.

## 7. Hình ảnh

- **Nguồn:** toàn bộ là ảnh/clip AI siêu thực (suy luận từ: đầu bếp đổi mặt giữa các video, bếp trắng giống nhau,
  vật thể quá sạch, có cảnh cận tay và hơi nước chuyển động nhẹ kiểu image-to-video). Không có người thật quay.
- **Cảnh:** cận tay làm bước nấu (60–70%), nguyên liệu trên thớt/bát, nồi đang sôi, thành phẩm trong bát,
  cảnh gia đình ăn (hiếm), đầu bếp nói với camera ở đầu và cuối.
- **Lớp đồ hoạ (template, lặp lại):**
  - phụ đề trắng viền đen trên hộp xám mờ ở đáy, rất to;
  - nhãn vàng viền xanh đậm góc trên phải tóm bước ("물에 한참 불리기", "센 불 + 들기름", "국간장 2술갈");
  - dấu ✕ đỏ lớn khi nói cách sai, ○ xanh khi đúng, chữ gạch ngang;
  - thẻ ghi chú trắng với ✕/○ từng dòng;
  - thanh đo "탁함 ↔ 맑음" có mũi tên;
  - "+1" khi thêm nguyên liệu, "!" khi lưu ý;
  - số to vàng ("30분").
- **Cố định:** logo tròn kênh góc trên trái, không nhạc nổi bật.

## 8. Mô tả, tag, bình luận

- Hai kiểu mô tả: (a) **công thức đầy đủ dạng checklist emoji** (🐟 손질 / 💧 물 붓기 1⃣–6⃣ / 🧂 간 / 💡 핵심 ✅), mời
  "댓글 펼쳐 놓고 따라 해 보세요"; (b) đoạn tóm tắt nỗi khổ + lợi ích + **타임라인 chapter 8–10 mục** + câu kênh cố định.
- Công thức đầy đủ cũng được **đăng làm bình luận ghim** (bình luận đầu tiên là bản checklist).
- 22–24 tag: luôn có `살림, 살림꿀팁, 시니어, 50대, 60대, 70대, 주부, 시니어요리, 60대요리, 집밥` + tên món + biến thể "끓이는법".
- Câu nhận diện kênh: "살림에서 손해 안 보는 방법만 골라 모아 온 오천년의 지혜".

## 9. Vì sao thắng, vì sao thua

| | Thắng (20–40 nghìn) | Thua (dưới 2 nghìn) |
|---|---|---|
| Món | Canh/hầm nấu thường xuyên, mùa đông | Món phụ nhỏ (진미채, 무생채) |
| Nỗi khổ | Ai nấu cũng gặp (canh đục, nhạt) | Hẹp (mực khô bị cứng) |
| Gắn dịp | Sau giỗ/lễ còn 북어포; kimchi 김장 chua | Không có dịp |
| So sánh đắt | "사골처럼", "해장국집", "식당 맛" | "끝까지 촉촉" (lợi ích nhỏ) |

## 10. Rủi ro khi làm theo

- **Chính sách YouTube:** hình AI hàng loạt + TTS + kịch bản lặp từng chữ là đúng kiểu "nội dung lặp lại/không chân thực".
  Phải tick "Altered or synthetic content" vì hình người là AI.
- **Độ đúng kỹ thuật nấu:** người xem lớn tuổi có kinh nghiệm sẽ bắt lỗi (dầu tía tô đun nóng). Mỗi mẹo cần lý do kiểm chứng được
  và lượng/thời gian hợp lý; nên **nấu thử** công thức trước khi đăng.
- **An toàn thực phẩm:** các câu "bao lâu vẫn ăn được", "mốc thì bỏ cả hộp" phải đúng khuyến cáo chính thức.
- **Hình AI vẽ sai món:** nguyên liệu, dụng cụ, màu canh phải khớp lời đọc (canh "trong" thì hình không được đục).
- **Lặp quá nhiều** làm người xem bỏ ("nói dài quá"); nên giữ khuôn nhưng cắt lặp.

## 11. Playbook cho ngách mới

1. **Chọn món nấu thường xuyên + một nỗi khổ ai cũng gặp + một dịp** (mùa, sau lễ, kimchi chua cuối đông).
2. **Một thói quen sai phổ biến** để cấm, và **một bí quyết có sẵn trong nhà** để giấu thành '이것'.
3. **Tiêu đề và thumbnail** theo mục 2–3; so với chuẩn đắt tiền (식당, 사골, 해장국집).
4. **Kịch bản** theo mục 5, 8–10 phút, lượng có quy đổi đời thường, dấu hiệu nhìn bằng mắt, **cắt bớt lặp**.
5. **Hình:** mỗi bước một cảnh cận tay khớp đúng lời; nhãn bước góc phải; ✕/○ cho sai/đúng; số to cho thời gian/lượng.
6. **Mô tả = công thức checklist** + chapter; ghim công thức; kết bằng bình luận một từ.
7. **Đăng đều**, làm tiếp các món canh/hầm theo mùa; đo bằng lượt xem/ngày và thích/1.000 lượt xem.
