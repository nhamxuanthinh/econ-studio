# Visuals → beats.json (cook)

The cooking is the content. The background of every beat is a **sharp, full-frame real clip** of the
step the line describes (no blur, no darkening: `studio` renders cook videos that way); small cards
sit in the corners and never cover the hands or the pot.

## Rhythm (measured on the reference)

- A new shot every 4-6 s; the subtitle changes every ~1.5 s (one line).
- Change `bg` when the step, ingredient or state changes, at least every 4 lines (the check warns).
- First 60 s: a new shot every ~2.5 s.

## Shots (the `bg` of a beat)

| shot | share | content |
|---|---|---|
| hands-step | 55-70% | close-up of hands doing the exact step (cutting radish, pouring water, skimming foam) |
| ingredient | 10-15% | the ingredient on a board or in a bowl |
| pot-state | 10-15% | the pot in the state the line says (boiling hard, milky, clear) |
| finished | ~5% | the dish in a bowl with steam: hook, reveal, outro |
| wrong-way | in hook/why | the bad result (cloudy broth, oil smoking) with a `mark` x |

**The picture must match the line**: state, colour, tool, amount. A "clear broth" line over a cloudy
pot is the worst error in this format. Generic shots (boiling pot, chopping green onion, ladling soup)
may repeat across videos; take them from the shared library first.

## Picture source (owner decision 2026-12-15: no self-filmed footage)

1. Shared library `data/library/stock/` (`studio lib-search`), then Pexels / Pixabay video, then
   YouTube CC BY clips (< 6 s), all through `studio stock-*` so licences are recorded.
2. Clips first (target >= 70% of backgrounds are video; the check warns below that); a photo only
   when no clip fits.
3. Query in English, concrete: `"ladle skimming foam from beef soup pot close up"`,
   `"korean radish slicing thin knife cutting board"`. Korean dishes are scarce on stock: search the
   action and the pot, not the dish name.
4. Never: channel logos or watermarks, readable brand labels, non-Korean dishes passing as Korean
   (a western stew for 소고기무국), faces in close-up.
5. Draw (`source: "draw"`) only stickers or icons, never a cooking background, unless nothing at all
   is found (the check warns).
6. Thumbnail image: a photo of the finished dish, steam, warm light (`kind: "thumb"`, 1280x720).

## Cards (at most 2 per beat, each in its own place)

| type | place | data | use |
|---|---|---|---|
| `step` | top right | `text` 2-12 chars | the step in a few words: "물에 한참 불리기", "국간장 2술갈". Most step lines |
| `mark` | centre right | `mark`: "x" or "o" | ✕ on the wrong way, ○ on the right way |
| `xo` | right | `items`: 1-3 × {mark: x\|o, text} | wrong vs right in one note |
| `meter` | top right | `left`, `right`, `value` 0-100 | a state scale: 탁함 ↔ 맑음, 질김 ↔ 부드러움 |
| `badge` | top right | `text`: "+1" or "!" | an extra ingredient / a warning |
| `num` | right | `value`, `unit`, optional `sub` ("딱") | a time or amount said in the line: 30분, 1.5L |
| `focus` | full screen | `text` with [key word] | the reveal of '이것', the punchline of a section (3-8 per video), alone |
| `checklist` | right | `title`, `items` | the recap, the ingredients |
| `question` | full screen | `q`, `a`, `b` | the A/B comment question in the outro, alone |
| `sticker` | right | `asset` | a cut-out ingredient (the '이것' when revealed) |

`step` and `mark`, or `step` and `num`, go well together. `meter` and `badge` share a place: never
both. Numbers on cards must be said in the section or be in `recipe.json`.

## beats.json

```json
{"beats": [
  {"line": "l01", "bg": "bg_soup_ladle", "cards": [{"type": "step", "text": "고기부터 볶기"}, {"type": "mark", "mark": "x"}]},
  {"line": "l02", "cards": [{"type": "num", "value": "30", "unit": "분", "sub": "딱"}]},
  {"line": "l03", "bg": "bg_radish_slice", "cards": [{"type": "step", "text": "5mm 나박썰기"}], "sfx": "pop"}
 ],
 "assets": [
  {"id": "bg_soup_ladle", "kind": "background", "source": "stock", "query": "ladle clear beef soup pot close up", "brief": "muôi múc canh bò trong, nồi gang"},
  {"id": "thumb_soup", "kind": "thumb", "source": "stock", "query": "korean clear beef radish soup bowl steam", "brief": "bát canh bò củ cải trong, hơi nước"}
 ]}
```

A beat without `bg` keeps the previous background.
