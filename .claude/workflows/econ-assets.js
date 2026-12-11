export const meta = {
  name: 'econ-assets',
  description: 'Fill every missing picture of one econ-video: real footage first, drawings for the rest, then gate',
  whenToUse: 'econ-video illustrate stage, or topping up pictures of an existing video. args: {slug}',
  phases: [
    { title: 'Plan', detail: 'list missing assets by kind' },
    { title: 'Fill', detail: 'footage and illustrator batches in parallel' },
    { title: 'Merge', detail: 'one writer applies plain flags and switches no-match to draw' },
    { title: 'Draw rest', detail: 'illustrators for no-match ids' },
    { title: 'Picture review', detail: 'independent look at every picture before render; rejects are re-picked or drawn' },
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

phase('Picture review')
const REJ = {
  type: 'object',
  properties: {
    rejects: { type: 'array', items: { type: 'object', properties: {
      id: { type: 'string' }, why: { type: 'string' }, action: { type: 'string', enum: ['repick', 'draw'] } }, required: ['id', 'why', 'action'] } },
  },
  required: ['rejects'],
}
const rev = await agent(
  `Slug \`${slug}\`. Independent PICTURE REVIEW (you did not pick or draw these). ${RUN} List the assets in data/studio/${slug}/beats.json, `
  + `then view them in grids of about 24: \`${S} preview-assets ${slug} <id> <id> ...\` prints a PNG path; Read every grid. `
  + 'For each picture, compare with its brief and the lines that use it (beats.json → script.json). Reject a picture that shows the wrong thing '
  + '(e.g. a pan with other food when the line is about gim), has large text, a logo or a watermark, an identifiable face in a negative role, '
  + 'a number or price when used on a number line without being drawn, is blurry or badly cropped, or a drawing that does not read. '
  + 'action "repick" = real footage should exist, try again; "draw" = draw it instead. Do not edit files.',
  { label: 'picture review', phase: 'Picture review', schema: REJ })
log(`picture review: ${rev.rejects.length} rejected`)
if (rev.rejects.length) {
  await agent(
    `${RUN} In data/studio/${slug}: move the files of these rejected assets into assets/_rejected/ (create it) so they count as missing, `
    + `and in beats.json set "source" to "stock" for action repick and to "draw" for action draw (delete "query" and "plain" for draw): `
    + `${JSON.stringify(rev.rejects)}. Use a short Python script. Report what you moved.`,
    { label: 'apply rejects', phase: 'Picture review', effort: 'low' })
  const redo = await listMissing('list rejected')
  const why = Object.fromEntries(rev.rejects.map(r => [r.id, r.why]))
  const re = await parallel([
    ...batches(redo.stock).map(b => () => agent(
      `Slug \`${slug}\`. Find NEW real footage/photos for these ${b.kind} assets: ${b.ids.join(', ')}. A reviewer rejected the previous pick: `
      + `${JSON.stringify(b.ids.map(i => [i, why[i] || '']))}. Do NOT edit beats.json; report picked, plain and no-match ids.`,
      { label: `repick ${b.kind} ×${b.ids.length}`, phase: 'Picture review', agentType: 'econ-footage', schema: FOOT })),
    ...batches(redo.draw).map(b => () => agent(
      `Slug \`${slug}\`. Draw these ${b.kind} assets from their briefs: ${b.ids.join(', ')}. Review notes: `
      + `${JSON.stringify(b.ids.map(i => [i, why[i] || '']))}. Preview and fix; write only these SVGs.`,
      { label: `redraw ${b.kind} ×${b.ids.length}`, phase: 'Picture review', agentType: 'econ-illustrator' })),
  ])
  const rf = re.filter(r => r && r.picked)
  const rPlain = rf.flatMap(r => r.plain), rNo = rf.flatMap(r => r.no_match)
  if (rPlain.length || rNo.length) {
    await agent(
      `${RUN} Edit data/studio/${slug}/beats.json (json, ensure_ascii=False, indent=1): set "plain": true on ${JSON.stringify(rPlain)}; `
      + `set "source": "draw" and delete "query" on ${JSON.stringify(rNo)}.`, { label: 'apply repick flags', phase: 'Picture review', effort: 'low' })
    await parallel(batches((await listMissing('list after repick')).draw).map(b => () => draw(b, 'Picture review')))
  }
}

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
return { slug, footage_batches: footB.length, draw_batches: drawB.length, plain, no_match: noMatch, rejected: rev.rejects }
