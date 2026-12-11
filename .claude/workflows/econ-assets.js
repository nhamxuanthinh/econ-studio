export const meta = {
  name: 'econ-assets',
  description: 'Fill every missing picture of one econ-video: real footage first, drawings for the rest, then gate',
  whenToUse: 'econ-video illustrate stage, or topping up pictures of an existing video. args: {slug}',
  phases: [
    { title: 'Plan', detail: 'list missing assets by kind' },
    { title: 'Fill', detail: 'footage and illustrator batches in parallel' },
    { title: 'Merge', detail: 'one writer applies plain flags and switches no-match to draw' },
    { title: 'Draw rest', detail: 'illustrators for no-match ids' },
    { title: 'Gate', detail: 'studio assets exit 0, check beats package' },
  ],
}

const slug = args.slug
const S = '.venv/Scripts/python -m studio'
const RUN = 'Run from the repo root (the session working directory) in Git Bash with PYTHONIOENCODING=utf-8.'
const LIST = {
  type: 'object',
  properties: {
    stock: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, kind: { type: 'string' } }, required: ['id', 'kind'] } },
    draw: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, kind: { type: 'string' } }, required: ['id', 'kind'] } },
  },
  required: ['stock', 'draw'],
}
const FOOT = {
  type: 'object',
  properties: {
    picked: { type: 'array', items: { type: 'string' } },
    plain: { type: 'array', items: { type: 'string' } },
    no_match: { type: 'array', items: { type: 'string' } },
  },
  required: ['picked', 'plain', 'no_match'],
}
const GATE = { type: 'object', properties: { ok: { type: 'boolean' }, output: { type: 'string' } }, required: ['ok', 'output'] }

const chunk = (xs, n) => xs.reduce((a, x, i) => (i % n ? a[a.length - 1].push(x) : a.push([x]), a), [])
// batches of ~12, never mixing kinds (backgrounds together, each character's poses together, thumb alone)
const batches = (items, n = 12) => {
  const by = {}
  for (const it of items) (by[it.kind] = by[it.kind] || []).push(it.id)
  return Object.entries(by).flatMap(([kind, ids]) => chunk(ids, n).map(b => ({ kind, ids: b })))
}
const listMissing = (label) => agent(
  `${RUN} Run \`${S} assets ${slug}\`. For every id in "missing", look up its asset in data/studio/${slug}/beats.json `
  + `and return it under "stock" if its source is "stock", else under "draw", with its kind (bg, sticker, polaroid, character, scene, thumb...). Change nothing.`,
  { label, phase: 'Plan', schema: LIST, effort: 'low' })
const draw = (b, phase) => agent(
  `Slug \`${slug}\`. Draw these ${b.kind} assets (source draw) from their briefs in beats.json: ${b.ids.join(', ')}. `
  + 'Follow your agent instructions, preview and fix. Write only these SVGs.',
  { label: `draw ${b.kind} ×${b.ids.length}`, phase, agentType: 'econ-illustrator' })

phase('Plan')
const todo = await listMissing('list missing')
log(`missing: ${todo.stock.length} stock, ${todo.draw.length} draw`)

phase('Fill')
const footB = batches(todo.stock), drawB = batches(todo.draw)
const results = await parallel([
  ...footB.map(b => () => agent(
    `Slug \`${slug}\`. Find real footage/photos for these ${b.kind} assets (source stock): ${b.ids.join(', ')}. `
    + 'Library first, then the providers your instructions list. Do NOT edit beats.json (other agents run in parallel): '
    + 'instead report ids you picked, ids whose picture is "plain" (no price, label or countable quantity), and ids with no acceptable match.',
    { label: `footage ${b.kind} ×${b.ids.length}`, phase: 'Fill', agentType: 'econ-footage', schema: FOOT })),
  ...drawB.map(b => () => draw(b, 'Fill')),
])
const foot = results.slice(0, footB.length).filter(Boolean)
const plain = foot.flatMap(r => r.plain), noMatch = foot.flatMap(r => r.no_match)
const lost = footB.length - foot.length
if (lost) log(`${lost} footage batch(es) returned nothing; their ids stay missing and are drawn below`)
log(`footage: ${foot.flatMap(r => r.picked).length} picked, ${noMatch.length} no-match`)

phase('Merge')
await agent(
  `${RUN} Edit data/studio/${slug}/beats.json with a short Python script (json load/dump, ensure_ascii=False, indent=1): `
  + `set "plain": true on assets ${JSON.stringify(plain)}; for assets ${JSON.stringify(noMatch)} set "source": "draw" and delete "query". `
  + `Then also switch to draw every asset that \`${S} assets ${slug}\` still lists in "missing_stock". Report what you changed.`,
  { label: 'apply flags', phase: 'Merge', effort: 'low' })

phase('Draw rest')
const rest = await listMissing('list still missing')
if (rest.stock.length) log(`still stock-missing after merge: ${rest.stock.map(x => x.id).join(', ')}`)
await parallel(batches(rest.draw).map(b => () => draw(b, 'Draw rest')))

phase('Gate')
let gate = null
for (let round = 1; round <= 2; round++) {
  gate = await agent(
    `${RUN} Run \`${S} assets ${slug}\` and \`${S} check ${slug} beats package\`. ok = assets exits 0 AND the check prints OK for both. `
    + 'output = the missing list and any check errors, verbatim.', { label: `gate ${round}`, phase: 'Gate', schema: GATE, effort: 'low' })
  if (gate.ok) break
  const again = await listMissing(`list missing ${round}`)
  await parallel(batches([...again.draw, ...again.stock]).map(b => () => draw(b, 'Gate')))
}
if (!gate.ok) throw new Error(`assets gate failed for ${slug}: ${gate.output}`)
return { slug, footage_batches: footB.length, draw_batches: drawB.length, plain, no_match: noMatch }
