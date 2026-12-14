# Script → script.json (cook)

Reference: 오천년의 지혜, 6 videos (`data/analysis/channel-cooking.md`). The template is the product;
reproduce its structure, but cut its repetition (viewers complain "too long").

## Audience and voice

- Korean home cooks aged 50-70+, mostly women who have cooked for decades. They know the dish; they
  want the one fix that makes it better, and they will catch a wrong technique.
- Narrator: a long-time home cook ("저도 살림하면서…"), not a chef. Warm, practical, a little bossy
  ("제발 … 마세요"), never mocking the viewer.
- Register: 합니다체 for key lines, 해요체 elsewhere; honorifics for the viewer ("하시는 분들", "드시는 댁").
- One idea per line; a line is one subtitle and one visual beat, 12-28 Korean characters.
- Length: 6-10.5 minutes (the gate estimates it at the voice's speed, ~325 characters/minute):
  about 2,000-3,400 characters. Shorter than the reference (8-11.5 min), which viewers call too long.
- Sensory words: 팔팔, 달달 볶다, 뽀얗게, 부들부들, 아삭, 흥건하게, 시어 꼬부라진. Max one per line.

## Amounts

Every amount is spoken twice: the measure and an everyday equivalent.
`물 1.5L, 큰 생수병으로 4분의 3쯤`, `무 600g, 중간 크기 무 3분의 1 토막`, `국간장 밥숟가락으로 두 숟갈`.
Every step that ends by judgement gets a **visual cue**: `무가 반쯤 비쳐 보이면`, `우유 탄 것처럼 뽀얘지면`.

## Sections (kinds, in order)

| kind | share | content |
|---|---|---|
| hook | 0-12% | title restated as line 1 → BAN ("제발 … 마세요") + soft blame ("여러분 스스로 … 만들고 계신 겁니다") → CHECK-NOW ("지금 당장 냉장고 …") → shared pain → CONFESSION ("저도 살림하면서 … 해 봤는데요", failed attempt) → PROMISE ("그래서 오늘은 …") → STAY-REASON (a bonus revealed at the end) |
| subscribe | ~1:00 | one short ask to subscribe and share, before the method. Max 2 lines |
| why | 12-20% | why the usual way fails: one simple mechanism (oil disperses in water → cloudy; salt pulls water → watery) |
| habit | 20-25% | the second wrong habit ("무심코 하다 망치는 습관"), optional |
| reveal | 25-35% | name '이것' / '이렇게' and why it works |
| step ×3-6 | 35-80% | "첫 번째 … 두 번째 …": amounts with equivalents, times, heat level, visual cues |
| myth | mid | "어떤 분들은 … 하시는데요" → correct it with the reason. 1-2 per video |
| extras | 80-90% | leftovers and reheating, half amounts for two people, substitutes, when to throw it away (food safety) |
| recap | 90-95% | "오늘 딱 세 가지만 기억하세요. 첫째 … 둘째 … 셋째 …" |
| outro | 95-100% | "어떠세요?" → TRY-ONCE ("오늘 당장 … 딱 한 번만 시험 삼아") → REGRET ("아, 그동안 내가 왜 … 싶으실 겁니다") → share as a gift → ONE-WORD COMMENT ("댓글창에 '○○'라고 딱 두 글자만") → thanks |

## Rules

- **'이것' stays hidden until `reveal`**, but must be something already in a Korean kitchen
  (쌀, 설탕, 다시마, 들기름, 술). Never a product to buy.
- The ban in the title is said in the hook and at most **3 more times** (the reference says it 5-8
  times; that is the "too long" complaint).
- Every claim of mechanism must be true and simple; no pseudo-science. If unsure, say less.
- Food safety lines (storage days, mould, reheating) follow `recipe-check.md`; never improvise.
- No brand names, no health cures ("혈압에 좋다"), no medical advice.
- The outro comment word is the dish or the result in 2 syllables (황태, 아삭, 촉촉).

## script.json schema

```json
{
  "ban": "고기부터 볶지",
  "hidden_fix": "끓는 물",
  "ab_question": {"q": "소고기무국, 고기부터 볶으세요?", "a": "볶아요", "b": "안 볶아요"},
  "sections": [
    {"id": "s01", "kind": "hook", "chapter": "고기부터 볶던 소고기무국, 이제 그만", "lines": [
      {"id": "s01-01", "text": "소고기무국 끓이실 때 제발 고기부터 볶지 마세요", "vi": "…"},
      {"id": "s01-02", "text": "딱 30분이면 끝납니다", "tts": "딱 삼십 분이면 끝납니다", "vi": "…"}]}
  ]
}
```

- `ban`: the exact banned phrase; the hook says it, the whole script at most 4 times.
- `hidden_fix`: the real name of '이것'/'이렇게'; never in the hook, said in `reveal`.
- `ab_question` (preferred: the reference gets 2-16 comments per video with its one-word ask) or
  `comment_word` (the outro must then say it).
- A line with digits needs `tts` with the number written as spoken; every number must be in
  recipe.json.
- `chapter`: a curiosity phrase (becomes a YouTube chapter), 8-10 per video.
- Gate: `studio check <slug> script` (6-10.5 minutes at the voice's speed).
