export const meta = {
  name: 'econ-assets',
  description: 'Fill every missing picture of one econ-video: real footage first, drawings for the rest, independent picture review, then gate',
  whenToUse: 'econ-video illustrate stage, or topping up pictures of an existing video. args: {slug}',
  phases: [
    { title: 'Plan', detail: 'list missing assets by kind' },
    { title: 'Fill', detail: 'footage and illustrator batches in parallel' },
    { title: 'Merge', detail: 'one writer applies footage results and lists what is left to draw' },
    { title: 'Draw rest', detail: 'illustrators for no-match ids' },
    { title: 'Picture review', detail: 'independent look at every picture before render; rejects are re-picked or drawn' },
    { title: 'Gate', detail: 'studio assets exit 0, check beats package' },
  ],
}

const slug = args.slug
const S = '.venv/Scripts/python -m studio'
const RUN = 'Run studio commands from the repo root (the session working directory) in Git Bash with PYTHONIOENCODING=utf-8.'
const ITEM = { type: 'object', properties: { id: { type: 'string' }, kind: { type: 'string' } }, required: ['id', 'kind'] }
const LIST = { type: 'object', properties: { stock: { type: 'array', items: ITEM }, draw: { type: 'array', items: ITEM } }, required: ['stock', 'draw'] }
const FOOT = {
  type: 'object',
  properties: { picked: { type: 'array', items: { type: 'string' } }, plain: { type: 'array', items: { type: 'string' } }, no_match: { type: 'array', items: { type: 'string' } } },
  required: ['picked', 'plain', 'no_match'],
}
const GATE = { type: 'object', properties: { ok: { type: 'boolean' }, output: { type: 'string' } }, required: ['ok', 'output'] }
const REJ = {
  type: 'object',
  properties: { rejects: { type: 'array', items: { type: 'object', properties: {
    id: { type: 'string' }, why: { type: 'string' }, action: { type: 'string', enum: ['repick', 'draw'] } }, required: ['id', 'why', 'action'] } } },
  required: ['rejects'],
}

const chunk = (xs, n) => xs.reduce((a, x, i) => (i % n ? a[a.length - 1].push(x) : a.push([x]), a), [])
// batches of ~12, never mixing kinds (backgrounds together, each character's poses together, thumb alone)
const batches = (items, n = 12) => {
  const by = {}
  for (const it of items) (by[it.kind] = by[it.kind] || []).push(it.id)
  return Object.entries(by).flatMap(([kind, ids]) => chunk(ids, n).map(b => ({ kind, ids: b })))
}
// The single writer of beats.json in this workflow: applies edits, then lists what is still missing.
const LISTING = `Then run \`${S} assets ${slug}\`; for every id in "missing" look up its asset in beats.json and return it under "stock" `
  + 'if its source is "stock", else under "draw", with its kind (bg, sticker, polaroid, character, scene, thumb...).'
const write = (edit, label, ph) => agent(
  `${RUN} ${edit ? `Edit data/studio/${slug}/beats.json with one short Python script (json load/dump, ensure_ascii=False, indent=1): ${edit} ` : 'Change nothing. '}${LISTING}`,
  { label, phase: ph, schema: LIST, effort: 'low' })
const footage = (b, ph, extra = '') => agent(
  `Slug \`${slug}\`. Find real footage/photos for these ${b.kind} assets (source stock): ${b.ids.join(', ')}. ${extra}`
  + 'Library first, then the providers your instructions list. Do NOT edit beats.json (other agents run in parallel): '
  + 'report ids you picked, ids whose picture is "plain" (no price, label or countable quantity), and ids with no acceptable match.',
  { label: `footage ${b.kind} ×${b.ids.length}`, phase: ph, agentType: 'econ-footage', schema: FOOT })
const draw = (b, ph, extra = '') => agent(
  `Slug \`${slug}\`. Draw these ${b.kind} assets (source draw) from their briefs in beats.json: ${b.ids.join(', ')}. ${extra}`
  + 'Follow your agent instructions, preview and fix. Write only these SVGs.',
  { label: `draw ${b.kind} ×${b.ids.length}`, phase: ph, agentType: 'econ-illustrator' })
const flags = (res) => {
  const f = res.filter(r => r && r.picked)
  const plain = f.flatMap(r => r.plain), no = f.flatMap(r => r.no_match)
  return { plain, no, edit: `set "plain": true on assets ${JSON.stringify(plain)}; on assets ${JSON.stringify(no)} set "source": "draw" and delete "query"; `
    + `also set "source": "draw" on every asset that \`${S} assets ${slug}\` lists in "missing_stock" after these edits.`
    + ' A thumbnail image that goes to "draw" cannot fill a photo thumbnail: if package.json thumbnail.style is "photo" and any of its images now has source "draw", set thumbnail.style to "band" in package.json (same Python script) and change the size of that image brief to "1280x450". A clip card needs a real video: never leave a kind "clip" asset with source "draw". If a clip asset would go to draw, set its kind to "scene" and change every card that uses it to {"type": "scene", "asset": <id>} (an illustration panel), so the drawing is valid.' }
}

phase('Plan')
const todo = await write('', 'list missing', 'Plan')
log(`missing: ${todo.stock.length} stock, ${todo.draw.length} draw`)

phase('Fill')
const footB = batches(todo.stock)
const res = await parallel([...footB.map(b => () => footage(b, 'Fill')), ...batches(todo.draw).map(b => () => draw(b, 'Fill'))])
const lost = footB.length - res.slice(0, footB.length).filter(Boolean).length
if (lost) log(`${lost} footage batch(es) returned nothing; their ids are drawn below`)
const f1 = flags(res.slice(0, footB.length))
log(`footage: ${res.slice(0, footB.length).filter(Boolean).flatMap(r => r.picked).length} picked, ${f1.no.length} no-match`)

phase('Merge')
const rest = await write(f1.edit, 'apply footage results', 'Merge')

phase('Draw rest')
await parallel(batches(rest.draw).map(b => () => draw(b, 'Draw rest')))

phase('Picture review')
const rev = await agent(
  `Slug \`${slug}\`. Independent PICTURE REVIEW (you did not pick or draw these). ${RUN} List the assets in data/studio/${slug}/beats.json, `
  + `then view them in grids of about 24: \`${S} preview-assets ${slug} <id> <id> ...\` prints a PNG path; Read every grid. `
  + 'For each picture, compare with its brief and the lines that use it (beats.json → script.json). Reject a picture that shows the wrong thing '
  + '(e.g. a pan with other food when the line is about gim), has large text, a logo, a channel logo or a watermark (look at the corners: YouTube logos are often faint and half-transparent), an identifiable face in a negative role, '
  + 'a number or price when used on a number line without being drawn, is blurry or badly cropped, or a drawing that does not read. '
  + 'action "repick" = real footage should exist, try again; "draw" = draw it instead. Do not edit files.',
  { label: 'picture review', phase: 'Picture review', schema: REJ })
log(`picture review: ${rev.rejects.length} rejected`)
if (rev.rejects.length) {
  const why = Object.fromEntries(rev.rejects.map(r => [r.id, r.why]))
  const note = (b) => `A reviewer rejected the previous picture: ${JSON.stringify(b.ids.map(i => [i, why[i] || '']))}. `
  const redo = await write(
    `first move the files of these rejected assets into data/studio/${slug}/assets/_rejected/ (create it) so they count as missing; then set "source" `
    + `to "stock" for action repick and to "draw" for action draw (delete "query" and "plain" for draw): ${JSON.stringify(rev.rejects)}.`
    + ' A thumbnail image that goes to "draw" cannot fill a photo thumbnail: if package.json thumbnail.style is "photo" and any of its images now has source "draw", set thumbnail.style to "band" in package.json (same Python script) and change the size of that image brief to "1280x450". A clip card needs a real video: never leave a kind "clip" asset with source "draw". If a clip asset would go to draw, set its kind to "scene" and change every card that uses it to {"type": "scene", "asset": <id>} (an illustration panel), so the drawing is valid.',
    'apply rejects', 'Picture review')
  const re = await parallel([...batches(redo.stock).map(b => () => footage(b, 'Picture review', note(b))),
                             ...batches(redo.draw).map(b => () => draw(b, 'Picture review', note(b)))])
  const f2 = flags(re.slice(0, batches(redo.stock).length))
  if (f2.plain.length || f2.no.length) {
    const left = await write(f2.edit, 'apply repick results', 'Picture review')
    await parallel(batches(left.draw).map(b => () => draw(b, 'Picture review')))
  }
}

phase('Gate')
let gate = null
for (let round = 1; round <= 2; round++) {
  gate = await agent(
    `${RUN} Run \`${S} assets ${slug}\` and \`${S} check ${slug} beats package\`. ok = assets exits 0 AND the check prints OK for both. `
    + 'output = the missing list and any check errors, verbatim.', { label: `gate ${round}`, phase: 'Gate', schema: GATE, effort: 'low' })
  if (gate.ok) break
  const again = await write('', `list missing ${round}`, 'Gate')
  await parallel(batches([...again.draw, ...again.stock]).map(b => () => draw(b, 'Gate')))
}
if (!gate.ok) throw new Error(`assets gate failed for ${slug}: ${gate.output}`)
return { slug, footage_batches: footB.length, plain: f1.plain, no_match: f1.no, rejected: rev.rejects }
