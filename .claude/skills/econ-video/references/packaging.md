# Packaging → package.json

Title and thumbnail decide whether the video is clicked. The scored rules Ti1-Ti5 and Th1-Th5 in
`topic-fit.md` come from comparing the channel's hits with its flops and override any example
below that contradicts them (no before/after pair, one hero object, a verdict quote, <= 40 chars). Both follow the reference channel's
fixed templates; the two carry DIFFERENT quotes so together they open two curiosity gaps
(title "명품인데도 안 삽니다" + thumbnail "똥값이 돼도 안 팔립니다"). The exact patterns, examples
and tag vocabulary per language are in `lang-<lang>.md` → Packaging patterns.

## Title

Opening quote (a first-person confession or complaint a viewer would say) → what used to be good
→ the paradox with one number → "the real reason" ending; top7 uses the TOP7 ending.

- Include a time contrast (used to queue for it → now unsold) and one concrete number.
- <= 70 characters preferred (Japanese <= 50), 100 hard limit. Write 3 candidates in `titles`, put the best in `title`.
- Stay truthful: the body must deliver what the title promises; a list video uses TOP7, not 진짜 이유.

## Thumbnail

Rendered by `templates/thumb.html` (1280×720) in one of two styles (`thumbnail.style`):

- **`photo` (default since 2026-12-12, learned from 숨은 설계):** ONE real photo fills the whole
  frame; `line1` and `line2` sit on top of it in huge white letters with a thick black outline,
  the key word of each line in `[ ]` turns yellow (`"[뒷면]부터 봅니다"`, `국산 [참깨]의 몰락`; a
  `line2` without brackets is all yellow); a curved red arrow points at the hero object:
  `arrow_at: [x, y]`, the arrow tip as fractions of the frame (0-1). Put the hero in the lower
  half or one side so the text on top does not cover it. The image is an asset with
  `kind: "thumb"`, `source: "stock"`, a landscape photo >= 1280 px wide, size `1280x720`, found by
  the footage agent: the hero object large and sharp, daylight or warm light, no text, logo or
  recognizable face (Th1-Th5 still apply). The tag sits bottom-right.
- **`band` (fallback):** when no real photo of the hero reads at small size, a drawing on top
  (1280×450) and the black band below:
- `line1`: white quote in quotes ("…" / 「…」), different from the title's quote.
- `line2`: cyan headline: "the fall of X" / "X TOP7" / a result clause.
- `tag`: lime slanted aside ending in ?! or ..?.
- Length limits per language are in the lang file; the template shrinks text that overflows,
  and small text is a failed thumbnail.
- `images`: asset ids; `image_briefs` describe them (for the footage agent in `photo` style, the
  illustrator in `band` style): one strong hero object, saturated colors, no text inside. `band`
  draws a single image 1280×450.

## Tags and hashtags

15-20 tags in the video's language (vocabulary in the lang file). `hashtags`: exactly 5, the first
is the object (`#김`, `#김값`, `#김수출`, `#물가`, `#노후생활`). YouTube shows the first 3 above the title.

## Description (`story`)

`description.txt` opens with `story`, then the 5 hashtags one per line (vertical), then key numbers,
chapters, sources and disclaimers (built by `package.py`). `story` is 250-700 characters, a story,
not a summary: the SENSE moment of the hook ("마트 냉장고 앞에서 … 들었다 놓으신 적 있으신가요?"), the
paradox with 2-3 real numbers, the question, the coined term and the character's name, the fair
counterpoint, and the practical promise. Every number comes from facts.json.

**Language rule**: title, thumbnail text, `story`, tags and hashtags are all in the video's language
(`brief.json` lang): a Korean video gets Korean, a Japanese video gets Japanese. Never mix scripts.
`check package` errors on a wrong language.

**Writing rule** (title, thumbnail and story): full punctuation (. , ! ?), numbers in Arabic digits
(3,000원, 10알 중 9알, 4.7배), light clickbait that the video actually delivers.

## package.json

```json
{
 "titles": ["...", "...", "..."],
 "title": "\"덜 마시는데 더 비쌉니다\" 우유값만 거꾸로 가는 진짜 이유",
 "thumbnail": {"style": "photo", "images": ["thumb_milk_shelf"], "arrow_at": [0.62, 0.72],
               "line1": "\"마트 가서 [깜짝] 놀랐다\"", "line2": "국산 [우유]의 몰락", "tag": "1리터 3천 원 그대로?!",
               "image_briefs": [{"id": "thumb_milk_shelf", "kind": "thumb", "source": "stock", "size": "1280x720",
                                 "query": "milk cartons supermarket fridge", "brief": "..."}]},
 "summary": "3-4 câu (ngôn ngữ của video) tóm tắt",
 "story": "đoạn mô tả kể chuyện 250-700 ký tự (ngôn ngữ của video), mở đầu description",
 "key_facts": ["f01", "f02", "f07"],
 "insight_note": "1 câu: thuật ngữ nghĩa là gì",
 "tags": ["우유값", "..."],
 "hashtags": ["#우유", "#우윳값", "#원유가격", "#물가", "#노후생활"],
 "disclaimer_extra": ""
}
```

`python -m studio check <slug> package --draft` before illustration, without `--draft` after.
