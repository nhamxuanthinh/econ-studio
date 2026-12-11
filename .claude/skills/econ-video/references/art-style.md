# Art style for SVG illustrations

All pictures are hand-written SVG. The house style is a **flat sticker illustration**: bold shapes,
dark outline, warm palette, readable at a glance from a phone screen. It stands in for the
reference channel's AI photos; clarity beats detail.

## Canvas and file

- One file per asset: `data/studio/<slug>/assets/<id>.svg`, root `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 W H">`.
- Sizes by kind: background 1920×1080, sticker 600×600, character 500×800, polaroid 640×460,
  scene 1600×900, thumb 640×450 (pair) or 1280×450 (single).
- Sticker and character: transparent background, the subject fills 80-90% of the canvas. The
  renderer adds the white outline and shadow.
- Background, polaroid, scene, thumb: fill the whole canvas edge to edge.
- Plain SVG only: shapes, paths, gradients, `<text>` only for labels that belong to the object
  (a 우유 / 牛乳 label on a carton, a price tag), written in the video's language
  (`brief.json` → `lang`) and drawn as the target country's version of the object (won vs yen
  price tags, Korean vs Japanese packaging and streets). Never draw digits (prices, years, percents): numbers live only on cards, where they are
  verified; a price tag is blank or shows ₩ alone; only a pack size printed on a package (1L,
  200ml, 25kg) is allowed (the beats gate rejects digits in `<text>`).
  No external images, no scripts, no
  filters heavier than a blur. Fonts: `font-family="Jua, Malgun Gothic"` for ko,
  `font-family="Yu Gothic UI, Meiryo"` for ja.

## Look

- Outline `#2b2622`, 6-8px on stickers/characters, 3-4px in backgrounds.
- Palette: cream #f7f0e1, warm beige #e8dcc6, wood #a77b52, red #e8412c, orange #ff7a1a,
  yellow #ffd43b, green #3fae5a / #7d9c6e, blue #2f7fd8 / #9bc3ec, skin #f2c9a5, gray hair #d6d2cc.
- Shading: one flat darker tone on the shadow side; highlights as a lighter flat shape. No photo
  textures.
- People: round head, simple dot eyes, short curved mouth showing the emotion of the brief
  (worried: brows up and mouth flat/down; happy: curved smile; surprised: open O mouth).
  Clothing colors and hairstyle from `characters[].look` stay identical across poses.
- Backgrounds read as a place in 1 second: shelves for a supermarket, stalls and awnings for a
  market, rows and hills for a farm, cranes and containers for a port, a kitchen counter and
  window. They are dimmed and blurred on screen, so big shapes matter, small details do not.
- Thumbnails are the exception to restraint: saturated colors, a big dramatic subject, high
  contrast, a strong focal object filling the frame (a mountain of salt, a stacked price tag,
  a shocked face holding a product).

## Done

A drawing is done when, viewed in `python -m studio preview-assets <slug> <ids…>`, the subject is
identifiable at thumbnail size, nothing is clipped at the canvas edge, and it matches its brief.
