# Visual plan → beats.json

The reference channel's later style: a dimmed, blurred background scene with paper cards and
cut-out stickers popping over it, a new picture about every 3 seconds, the background changing
every 15-22 seconds. The renderer (`studio/templates/cards.js`) draws every card type below;
you choose types and fill data. All card text is in the video's language (`brief.json` →
`lang`; the examples below are Korean); briefs for the illustrator are in Vietnamese and name the
country so objects, prices and streets look local.

## Pacing

- One beat per script line (the renderer shows the line as the subtitle). Every line gets a beat.
- Change the card on every line. Repeat a card only to hold a list that is being read aloud.
- `bg` changes when the place/subject changes, every 4-7 lines; the first beat must set `bg`.
- The hook is the densest: a different card type on each of its lines, numbers on cards.
- Mix: per section at least 3 different types; stickers/characters/polaroids for people and
  objects, data cards for numbers, `big` for 첫째/둘째/셋째/7위 and twists, `term` when the coined
  term is introduced, `question` on the cta's A/B line.

## Numbers on cards

Every number on a card must appear in the same section's narration or in the facts those lines
cite (the check enforces this; the reference channel showed 8,500원 while saying 11,000원).
Write numbers the way the source does (26.2, 7,114원). Prefer cards that turn one spoken number
into a picture: `stat` for one number, `vs` for then/now, `bars` for 3-5 values, `donut` for a share,
`gauge` for a judgement scale.

## Card catalog (`cards`: list of 1-2)

| type | fields |
|---|---|
| stat | label, value, unit, sub |
| vs | title, left {label, value, mark}, right {label, value, mark}; mark ✓ ✕ ↑ ↓ |
| donut | value (0-100), display ("62%" or "넷 중 셋"), label, sub |
| gauge | value (0-100), label, left, right |
| bars | title, unit, items [{label, value, display?, highlight?}] (2-5) |
| timeline | title, items [{when, text}] (2-4) |
| checklist | title, items [{text, mark}] (2-4) |
| polaroid | asset, caption (handwritten, <= 12 chars), tag |
| sticker | asset, tag, small? |
| character | asset, name ("문 씨 (가상)"), tag ("72세") |
| note | text (sticky note, <= 16 chars, \n allowed) |
| headline | outlet, title (<= 24 chars, a paraphrase in news style), date |
| big | text (<= 6 chars: 첫째, 7위, ???, ½), color yellow/red/white/cyan, sub |
| term | term, gloss, label ("오늘의 말") |
| question | q, a, b |
| scene | asset (a full illustration panel) |

Two cards side by side: an asset card (sticker/character) plus a data card works best.

## Beat fields

```json
{"line": "s02-03", "bg": "bg_dairy_farm", "topic": "둘째, 남는 우유", "source": "2025년 · 낙농진흥회",
 "cards": [{"type": "sticker", "asset": "milk_carton", "tag": "남는 우유"},
           {"type": "stat", "label": "원유 재고", "value": "1.2", "unit": "만 톤", "sub": "1년 새 두 배"}]}
```

- `topic`: the small label at top-left (defaults to the section chapter); for top7 put "7위 핫팩".
- `source`: tiny citation under it, "YYYY년 M월 · outlet" of the fact the line uses.

## Asset list

`assets`: every asset id used by beats, with a brief for the illustrator:

```json
"assets": [
 {"id": "bg_dairy_farm", "kind": "background", "source": "stock", "query": "dairy cows barn morning",
  "brief": "chuồng bò sữa buổi sáng, nhìn từ cửa chuồng"},
 {"id": "milk_carton", "kind": "sticker", "source": "draw", "brief": "hộp sữa 1L giấy kiểu Hàn, chữ 우유, nghiêng nhẹ"},
 {"id": "char_moon_worried", "kind": "character", "source": "draw", "brief": "문 씨 할머니 (xem characters.look), đứng, tay cầm hộp sữa, mặt lo lắng"},
 {"id": "polaroid_market_1980", "kind": "polaroid", "source": "draw", "brief": "chợ truyền thống thập niên 80, xe đẩy sữa"}
]
```

### Source: real footage or drawing

Each asset carries `source`: `stock` (free-license footage/photo found by `econ-footage`) or `draw`
(SVG by `econ-illustrator`). The picture must show what the line says; real or drawn comes second.

- **Mix:** real pictures carry 50–70% of the background screen time; drawings carry the rest.
  Under 40% real, a 20-minute video looks flat; over 80% usually means shots forced onto lines they
  do not fit.
- **Real** suits a generic, filmable subject: a dairy aisle, cows in a barn, a container port, a
  factory floor, an office.
- **Draw** suits what no stock shot shows exactly: the fictional characters, Korean history or
  nostalgia (a 1980s alley), objects with Korean text, and ideas (a one-way road for a price that
  only rises, gears, scales). A fitting drawing beats a near-miss photo.

- **background** → `stock`: a video clip, or a real photo when a photo shows the line better (a
  specific place, a document, a product shelf); the renderer blurs and darkens both and pans a
  photo slowly. Aim for roughly two thirds video, one third photo. A stock clip is an excerpt under
  6 s: it plays once, then the background holds its last frame. Write `query` in
  English, concrete and filmable: "supermarket dairy aisle", "dairy cows barn morning",
  "container ship port aerial", "milk bottling factory line". Change background every 15–25 s, so a
  video needs 30–50 background ids; repeat one only after a gap.
- **sticker** of a generic real object (cow, coins, tractor, cheese, grain sack) → `stock` photo,
  cut out. An object carrying text in the video's language (a Korean milk carton, a price tag, a
  Korean newspaper) → `draw`.
- **character** (any named, fictional person) → always `draw`. A real stranger's photo must never
  play the fictional 순자 할머니 or a "struggling farmer".
- **polaroid** → the way to show a real photo sharply on screen (backgrounds are blurred): use it
  wherever a real picture illustrates the line — a farm, a factory, a port, a store shelf. `stock`
  photo for a place or thing ("1980s Seoul street" rarely exists; a "dairy
  farm aerial" does); `draw` when it shows the fictional character.
- **thumb** → `stock` photo when a real photo of the hero object exists, else `draw`.

`query` is required for `stock`; the brief still describes what the picture must show.

Kinds and canvases: background 1920×1080 (full scene), sticker 600×600 (single object, transparent
background), character 500×800 (full body, transparent), polaroid 640×460 (full scene), scene
1600×900. Reuse ids from `studio/library/` (listed by `python -m studio assets <slug>`) instead of
redrawing them. Plan 30-50 backgrounds (mostly stock video) and 25-45 other assets per video; each character gets
2-4 poses with ids `char_<id>_<pose>`.

`python -m studio check <slug> beats --draft` until `beats: OK`.
