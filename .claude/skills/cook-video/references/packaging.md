# Title, thumbnail, description, tags (cook)

## Title (60-100 characters)

`[dish] + 제발/앞으로 + [common habit] + 마세요! + '이것'/'이렇게' + [concrete result vs an expensive standard] + 초간단 [dish] 비법`

Examples from the reference:
- 황태국 제발 들기름에 달달 볶지 마세요! '이렇게'만 끓이면 30분 만에 사골처럼 뽀얗게 우러납니다!
- 김치찌개 제발 맹물만 붓고 끓이지 마세요! 집에 있는 '이것' 한 줌이면 … 식당 김치찌개처럼 …
- 소고기무국 제발 고기부터 참기름에 볶지 마세요! '이렇게'만 끓이면 국물이 탁하지 않고 맑고 시원합니다!

Rules: the habit must be one most viewers really do; the result is visible or tasteable; the
expensive standard (사골, 식당, 해장국집, 비싼 소고기) makes the saving concrete; one number (30분, 한 줌).
The title promise must be delivered by the script, the exact amounts and time included.

## Thumbnail (1280×720)

- Right half: photoreal finished dish, steam, a hand with a ladle or chopsticks, warm kitchen blur.
- Left: 4 lines of very large Korean text, heavy black outline, each line its own colour:
  1. dish name — yellow;
  2. the banned habit ("들기름에 볶지 말고") — green or pink;
  3. **'이것'/'이렇게' + verb** — white on a red band, or red text;
  4. the result + "!!" — cyan or green.
- Optional: a full-frame pink border (김치찌개 video).
- Text is a shortened title; no new claim on the thumbnail.

## Description

Lead with the recipe as a checklist (viewers cook from it):
```
📌 오늘 영상 핵심 정리 ✨
<2-3 lines: the pain, warm>
🐟 손질 (amounts, servings)
🔹 …
💧 끓이기 (순서대로)
1⃣ … 2⃣ … (each with time/heat/cue; ❌ for the wrong way)
🧂 간 맞추기
💡 핵심 포인트 ✅ …
💬 도움 되셨다면 댓글에 "<word>" 딱 두 글자만
<channel line>
```
Then `🕒 타임라인` (8-10 chapters, each a curiosity phrase, not a step label) and 5 hashtags.
The '이것' may stay hidden in the description with a timestamp ("영상 03:48에서 확인하세요 👀").

## Pinned comment

The same checklist as the description (the reference pins it as the first comment).

## Tags (22-24)

Always: 살림, 살림꿀팁, 시니어, 50대, 60대, 70대, 주부, 시니어요리, 60대요리, 집밥.
Then the dish, its variants and "<dish>끓이는법/만드는법", the key ingredient, the occasion
(명절남은음식, 겨울국).

## package.json schema

```json
{
  "title": "소고기무국 제발 고기부터 볶지 마세요! '이렇게'만 끓이면 국물이 맑고 시원합니다! 초간단 소고기무국 비법",
  "titles": ["alternative title 1", "alternative title 2"],
  "thumbnail": {"lines": ["소고기무국", "고기부터 볶지 말고", "['이렇게'] 끓이면", "맑고 시원합니다!!"], "images": ["thumb_soup"]},
  "intro": "국 끓일 때마다 냄비 가장자리에 거무스름한 거품 띠가 남으셨죠? …",
  "hashtags": ["#시니어요리", "#살림꿀팁", "#소고기무국", "#무국끓이는법", "#겨울국"],
  "tags": ["살림", "살림꿀팁", "시니어", "50대", "60대", "70대", "주부", "시니어요리", "60대요리", "집밥", "…"]
}
```

`thumbnail.lines`: 3-4 lines, coloured yellow / green / white / cyan by position (override with
`colors`); `[ ]` puts a word on a red band. The description and pinned comment are built by
`studio produce` from recipe.json (ingredients, numbered steps with heat, time and cue), the recap
lines, the chapters and the A/B question; do not write them by hand. Gate: `studio check <slug> package`.
