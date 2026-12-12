# Script → script.json

The reference channel (얄궂은 경제학, Korea, 40k subscribers, a 1.05M-view video in 2 days) runs one
fixed template. Reproduce it exactly; the template is the product. This file is the structure,
shared by every market. The wording (key lines, phrase bank, number reading, audience register)
comes from `lang-<lang>.md`, where `<lang>` is `brief.json` → `lang`. Read both.

## Audience and voice

- Viewers are aged 60+ in the target country. Every sentence must be understood on first hearing.
- One idea per line. A **line** is one subtitle and one visual beat; length limits are in the
  lang file.
- Numbers spoken as everyday quantities (three in four, a football pitch, a 25-ton dump truck).
  Percent signs belong on cards, rarely in speech.
- Calm, fair, slightly nostalgic. The packaging is dramatic; the narration never is. Say who is
  NOT at fault.

## Two formats

`format: "single"` — one paradox, three causes. Section flow (kinds, in order). Words in CAPS are
**key lines**; their wording per language is in the lang file.

| kind | share | content |
|---|---|---|
| hook | 0-5% | paradox with numbers → viewer's own confession quote → common explanation → HALF-RIGHT → PROMISE |
| context | 5-12% | THREE-ODD-THINGS or history; a surprising dated fact |
| character | 12-22% | a fictional composite person of the viewers' generation, disclosed in narration (FICTIONAL), sensory memory then today's dilemma |
| term | ~25-40% | TERM-COIN: coin ONE short term (2-5 syllables/morae); repeat it >= 3 times overall |
| point ×3 | 40-75% | FIRST / SECOND / THIRD; each opens with the cause, gives 2-3 numbers, ends with a BRIDGE |
| twist (optional) | mid | TWIST — who benefits / unexpected fact |
| fair | 75-82% | FAIR: the other side; also mention each viewer controversy from facts.json in 1-2 sentences |
| worry | 82-88% | the remaining worry, 1-2 items, why it matters to us |
| tips | 88-94% | exactly 3 actions viewers can do this week |
| ending | 94-98% | return to the opening scene/character, close the hook's loop, restate the term |
| cta | last | A/B question (same as `ab_question`), ask to comment A or B, subscribe and like, fixed sign-off |

`format: "top7"` — a ranked list. Flow: hook (reveal what rank 1 is about up front) → context →
term → rank ×7 (7th → 1st, one criterion stated once) → twist (who gains) → worry → ending → cta.
Each rank section: name the item, 2-3 numbers, why it ranks there, a NEXT bridge. Plant a small
question in 7th and answer it at about 40%.

Length: single 15.5-19.5 min, top7 17-23 min, at the lang file's characters/min (spaces
excluded). The check computes this.

## Hook formula (first 40-50 seconds, ~10-14 lines)

Scored against H1-H5 in `topic-fit.md`: object + money figure in the first sentence, the
paradox before 0:30 (~160 spoken characters), a home memory of the object near 1:00, a promise of
a check on the viewer's own item before 1:15.

Open with a **sensory moment** (owner's choice 2026-12-12, learned from 숨은 설계, whose hook runs
"고속도로를 달리다 보면 … 바퀴 밑에서 덜컹, 덜컹 … 여러분도 한 번쯤 느껴 보셨을 겁니다"): the viewer
should feel they are standing there before any explanation starts.

1. SENSE: a present-tense everyday moment with the object, told through one or two senses (what
   you see on the shelf, the sound, the smell of roasting, the weight in the hand), and the
   object's price or quantity in that same first sentence (keeps H1). "마트 냉장고 앞, 국산 흰 우유
   1리터를 집으면 3천 원이 찍힙니다."
2. SHARED: one short line that makes it the viewer's own memory ("여러분도 한 번쯤 느껴 보셨을 겁니다").
3. Paradox as a question with two numbers, then and now ("그런데 왜 …일까요?").
4. A first-person quote from a viewer-like person.
5. EASY-ANSWER → dismissal: name the answer everyone assumes and knock it down in two beats
   ("그냥 수입이 많아서일까요? 아닙니다."), then HALF-RIGHT (single) / the reveal of rank 1's theme (top7).
6. PROMISE as a list of 2-3 concrete surprises the video will open ("… 이유, … 라는 사실, 그리고 …까지"),
   ending with the check the viewer can do on their own item (H5).

Limit the "not A but B" construction to 5 per script; the reference scripts overused it (17-21).

## Numbers and the voice engine

The TTS reads digits unpredictably (the reference channel's "10도" became "열 도" and viewers
mocked it). Every line whose `text` contains a digit carries a `tts` field with every number
written out in words exactly as it should be read; the lang file gives the rules.

## Facts discipline

- Every line with a number lists the fact ids it relies on in `facts`, and the gate checks that
  every number spoken in `text` occurs in those facts (claim, value, quote, as_of). Rounding is
  allowed (<= 5%) only when the line says so (쯤, 약, 안팎, 가량 / 約, ほど, 前後). Ranks (N위/N位)
  and a per-unit 1 (1리터, 1인당) are exempt. A number you calculated needs a derived fact
  (research.md); a myth you refute ("미국은 500원") needs a fact quoting where the myth appears.
- Words without numbers are not machine-checked, so the reviewer checks every factual claim
  (cause, "first", "most", who did what) against a quote; anything unsupported is cut.
- Speak only what the fact says; keep the measure (retail vs farm-gate) consistent within a comparison.
- Hedge low-confidence facts (the lang file has the hedge words).

## script.json

```json
{
 "format": "single",
 "coined_term": "거꾸로 장부",
 "characters": [{"id": "moon", "name": "문 씨 할머니", "fictional": true, "age": 72, "look": "đồ vẽ: tóc bạc búi, áo len xanh lá, tạp dề kem"}],
 "sections": [
  {"id": "s01", "kind": "hook", "chapter": "덜 마시는데 더 비싼 우유",
   "lines": [{"id": "s01-01", "text": "3년 전보다 우유를 덜 마시는데 값은 더 올랐습니다.",
              "tts": "삼 년 전보다 우유를 덜 마시는데 값은 더 올랐습니다.", "vi": "...", "facts": ["f01", "f02"]}]}
 ],
 "ab_question": {"q": "우유, 여러분은 어떻게 고르세요?", "a": "비싸도 국산", "b": "싸면 수입산도 괜찮다"}
}
```

- All viewer-facing text (`text`, `tts`, `chapter`, `name`, `coined_term`, `ab_question`) is in
  the video's language; `look` and `vi` are Vietnamese for the owner and the illustrator.
- `chapter` becomes the YouTube chapter title (<= 20 chars); consecutive sections may share one.
- Line ids are `<section id>-NN`. `vi` is a faithful Vietnamese translation for the owner.

Run `python -m studio check <slug> script` until `script: OK`.
