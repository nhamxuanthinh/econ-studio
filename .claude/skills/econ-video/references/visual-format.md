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
- **Real first.** The second reference channel (숨은 설계, 2026) runs almost entirely on real
  footage and photos: tilted polaroids of real photos over a dark blurred scene, real clips shown
  sharp. Follow it: for every person-less object or place prefer a real polaroid, real sticker or
  `clip` over a drawing; drawings stay for characters, local-language text and ideas
  (picture-source.md).
- **Focus screens.** On the punchline or turn of each section (the twist, "그런데…", the hidden
  reason, a one-line verdict) use a `focus` card: the whole frame goes dark and one short phrase
  stands alone, its key word in gold. About one per section, 6–12 per video, never on consecutive
  lines; the text is a 2–8 word condensation of the line, not a copy of the subtitle.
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
| vs | title, left {label, value, mark, asset}, right {label, value, mark, asset}; mark ✓ ✕ ↑ ↓. `asset` (optional) puts a picture above each side: use it whenever the line compares two things that can be seen (domestic vs imported pack, fresh vs old 김, big farm vs small farm); both sides get one or neither |
| clip | asset (a real video, `.mp4`), label, caption, tag. A sharp video window (1040×585, white frame) on the right with the caption on the left: the moment the viewer should actually SEE the real thing (laver nets hauled up, a ship being loaded, toasting gim). Always the only card of its beat. The clip plays once (under 6 s) then holds its last frame, so give it 1–2 lines (about 4–9 s). Plan 8–14 per video (the gate warns under 8), wherever a real scene can be filmed: work, machines, harvest, ports, shops, cooking; never on consecutive lines; a number line takes one only if the asset is `plain` |
| focus | text (1–2 lines, each <= 14 chars, `\n` between; put the key phrase in `[ ]` to color it gold: "일부러, [계산해서]", "남는 쌀이 왜\n[더 비싸졌을까]"), sub (optional small grey line). Full-frame dark screen, the subtitle stays. Always the only card of its beat |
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
 {"id": "milk_bottle", "kind": "sticker", "source": "stock", "query": "glass milk bottle isolated", "brief": "chai sữa thủy tinh trơn, không nhãn"},
 {"id": "price_tag_won", "kind": "sticker", "source": "draw", "brief": "thẻ giá siêu thị Hàn, chữ '원' lớn, không số"},
 {"id": "char_moon_worried", "kind": "character", "source": "draw", "brief": "문 씨 할머니 (xem characters.look), đứng, tay cầm hộp sữa, mặt lo lắng"},
 {"id": "polaroid_market_1980", "kind": "polaroid", "source": "draw", "brief": "chợ truyền thống thập niên 80, xe đẩy sữa"}
]
```

### Source: real footage or drawing

Each asset carries `source` (`stock` or `draw`) and, for stock, an English `query` that is concrete
and filmable ("supermarket dairy aisle", "dairy cows barn morning", "container ship port aerial").
Choose `source` by `picture-source.md`: it holds the decision test, the mix target, the number-line
rule and the legal limits.

Kinds and canvases: background 1920×1080 (full scene), sticker 600×600 (single object, transparent
background), character 500×800 (full body, transparent), polaroid 640×460 (full scene), scene
1600×900. Reuse ids from `studio/library/` (listed by `python -m studio assets <slug>`) instead of
redrawing them. Plan 30-50 backgrounds (change every 15-25 s) and 25-45 other assets per video; each character gets
2-4 poses with ids `char_<id>_<pose>`.

`python -m studio check <slug> beats --draft` until `beats: OK`.

## Transitions (editor rules, applied automatically at render)

Hard cut is the default. `render.transition_plan` puts a transition only where the join means
something, always the same effect for the same meaning (never random). Only the background
dissolves; the new line's cards and subtitle appear clean from the first frame, and the video length
does not change (the transition replaces the first frames of the next scene).

| Join | Effect | Meaning |
|---|---|---|
| into a `character` / `ending` section | `dissolve` 0.7 s | storytelling, back to the person |
| into a `twist` section | `zoomin` 0.5 s | the reveal |
| new chapter | `fadeblack` 0.8 s | a breath, a new idea |
| new section in the same chapter | `fade` 0.5 s | soft change of point |
| clip card (real evidence) appears | `smoothleft` 0.5 s | "next piece of evidence" |
| drawn <-> real background | `fade` 0.4 s | soften the style jump |
| real -> real in the same section | cut | reportage rhythm |

Override on the first line of a scene in beats.json: `"transition": "none"` or an xfade name with
optional seconds (`"fadeblack:1.0"`, `"wipeleft"`). Use it rarely: for a deliberate hard cut into a
shock number, or a held fade before the ending. The plan of a render is in `frames/transitions.json`.

## Sound effects (editor rules, applied automatically at render, every language)

The channel's own sound kit lives in `studio/sounds/` (in git; table in its README.md).
`studio/sfx.py` places one sound at the start of a line, under the voice (its loudest moment 12 dB below the voice's average), by the same
kind of fixed meaning as transitions. **The rules are the same for every language** (ko, ja, any
language added later): they read card types, section kinds and symbols, never the words, so no
per-language setup is needed and no rule may depend on one language's wording.

| Moment | Sound |
|---|---|
| `focus` card | reveal (always) |
| first line of a `twist` section | whoosh (always) |
| last line of the video | shimmer_up (always) |
| first line of the video | sparkle |
| `term` card | ding_up |
| `question` card, `big` with `?` / `？` | hmm |
| new `clip` card | whoosh |
| first line of `tips` | success |
| `big` on a section's first line (first/second, rank) | ding |
| data card with `↑` | rise |
| `checklist`, first sticker/polaroid of a section | pop |
| a new character appears | plunk |

Apart from the "always" rows, sounds are at least 9 s apart (about 3 per minute). You rarely need to
touch this. Override a line in beats.json with `"sfx": "none"`, a sound name (`"rise"`) or a list
(`["whoosh", "reveal"]`); `package.json` `"sfx": "none"` turns them off for a video. Preview with
`python -m studio sfx <slug>`; the plan of a render is in `frames/sfx.json`.
