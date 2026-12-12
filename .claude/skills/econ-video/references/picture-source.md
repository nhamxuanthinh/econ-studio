# Picture source: real video, real photo, or drawing

The one rule set for choosing where each picture comes from. The visual director decides `source`
per asset with it, the footage agent judges picks by it, the producer checks the render against it.

Every asset in `beats.json` → `assets` carries `source`:
- `stock`: free-license video or photo, found and licensed by `econ-footage`;
- `draw`: SVG drawn by `econ-illustrator`.

## 1. The test, in order

1. **Fit.** The picture shows what the line says. Real or drawn comes second.
2. **Can a camera film it?** The subject is a generic, present-day thing anyone could shoot (a dairy
   aisle, cows in a barn, a port, a factory floor, an office, a highway) → real. The country it was
   filmed in does not matter: a Western barn, shop or port illustrates a Korean line as well, since
   the picture only has to show the thing the line names.
3. **Can it only be drawn?** → drawing:
   - the fictional characters and anything showing them;
   - the past or a memory with no matching footage (a 1980s Korean alley, a milkman at the gate);
   - an object or sign carrying text in the video's language (a Korean milk carton, a price tag,
     a 우유·유제품 aisle sign, a Korean newspaper, won notes);
   - an idea (a one-way road for a price that only rises, gears, scales, a barrier opening).
4. **Lines that state a number → no number in the picture.** On a line whose text holds a figure
   (price, %, tonnes, a year), a real sticker, polaroid or scene must carry no price tag, readable
   label, pack size or countable quantity that could contradict the narration. A plain object (a
   cow, a glass milk bottle, a truck, cheese) is fine. The footage agent marks such an asset
   `"plain": true` after looking at it; the gate rejects an unmarked stock card on a number line.
   The blurred background follows the same test (a herd, a ship, a road: fine; a priced shelf: no).
5. **Near miss = drawing.** A real shot of a neighbour of the subject (milking cups for a milk tank,
   a generic factory for an ice-cream line) is a no-match. Another country is not a near miss.
   A fitting drawing beats it.

## 2. Video or photo (for a real picture)

- **Video** when the subject moves or lives: animals, machines running, traffic, ships, pouring,
  crowds far away. It gives the video its pulse.
- **Photo** when the subject is still or specific: a shelf, a building, a document, a product, a
  place that has no good clip. The renderer pans it slowly.
- Aim for about two thirds video, one third photo among real backgrounds.

## 3. Mix per video

- Target (raised 2026-12-12 at the owner's request, after the footage-first style of 숨은 설계):
  real pictures carry **70–85% of the background screen time**; drawings the rest. It is a target,
  never a quota: fit decides each picture, and drawings fill whatever footage cannot.
- A topic with little filmable footage simply ends with more drawings. Under 60% the gate warns,
  asking for one more look for filmable lines that were drawn by habit (search Western footage
  too); when the search found nothing that fits, the video goes on as it is.
- Over 92% usually means shots forced onto lines they do not fit: the gate warns, and the near
  misses go back to drawings.
- Sharp real pictures matter as much as backgrounds: plan 8–14 `clip` cards and make most
  polaroids real photos.
- A real clip can also be shown sharp in a `clip` card (video window with caption, see
  visual-format.md) instead of only blurred behind the cards: use it where seeing the real
  scene is the point of the line; 8–14 per video.
- Stickers and polaroids lean real: the sharp pictures on screen are real cutouts wherever a
  physical object exists. Drawings stay for characters, local-language text, brands and ideas.
- Change the background every 15–25 s (30–50 background ids for 20 minutes); reuse an id only after
  a gap. Alternate real and drawn across a section, so neither runs for minutes.

## 4. By asset kind

| kind | default | real when | draw when |
|---|---|---|---|
| background | by the test above | generic filmable scene | character's home, the past, an idea |
| sticker | **real cutout** | any physical object a photo can show (milk bottle, carton, cow, coins, cheese, fridge, truck, phone, scale) | text in the video's language is the point (a price tag, a sign, a contract), a specific local brand, an icon or idea (gears for a mechanism, a one-way sign as metaphor, comment bubbles) |
| character | draw, always | never | always |
| polaroid | **real** | a real place, thing or scene shown sharply (backgrounds are blurred): a farm, a port, a shelf, an old-style kitchen | it shows a character |
| thumb | **real** (`photo` style, packaging.md) | a real landscape photo of the hero object reads at 160 px | no such photo: draw it and use `band` style |

## 5. Legal limits (never waived)

- Sources: Pixabay and Pexels (their own licenses), Openverse photos under CC0, Public Domain or
  CC BY, and YouTube videos whose owner set "Creative Commons Attribution" (`stock-pick` reads the
  license from the video page and refuses any other). Nothing from image search, standard-license
  YouTube, news sites or social media: cutting a clip short does not make it licensed.
- YouTube CC widens the pool when Pixabay and Pexels lack the subject. Its clips often carry burned-in subtitles, channel logos and vlogger faces: take only a
  stretch free of them.
- **No channel logo, ever**, faint and half-transparent watermarks included. Cut it off with
  `--crop` when it sits at an edge, otherwise use another stretch or candidate. `stock-pick` and
  `lib-use` detect logos in YouTube clips and refuse a pick that keeps one (`studio/logo.py`).
- A video is used as an excerpt **under 6 s**: `stock-pick` cuts it to 5.9 s, it plays once, then
  the background holds its last frame. The gate rejects longer clips.
- A recognizable face never plays a fictional or negative role (a "bankrupt farmer", a "greedy
  dealer"); people in real pictures are small, from behind, or hands only.
- No large readable text as the subject (a sign, a headline), no brand logo as the subject, no
  watermark. Small incidental text in the scene is fine.
- Every downloaded file has its record in `licenses/` (written by `stock-pick` only). CC BY credits
  are printed in the description automatically.

## 6. Without a stock key

`studio doctor` shows no PIXABAY/PEXELS key → photos come from Openverse and clips from YouTube CC
only; when those give nothing that fits, the asset is `draw`.
