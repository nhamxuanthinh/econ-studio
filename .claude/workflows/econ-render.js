export const meta = {
  name: 'econ-render',
  description: 'Render one econ-video, QA every sheet and the thumbnail, fix and re-render until clean',
  whenToUse: 'econ-video render stage, or after editing beats of an existing video. args: {slug, dry}',
  phases: [
    { title: 'Render', detail: 'studio produce' },
    { title: 'QA', detail: 'read every sheet and the thumbnail; fix beats.json' },
    { title: 'Redraw', detail: 'illustrators for assets QA rejected' },
  ],
}

const slug = args.slug, dry = args.dry === true   // ai33 voice by default (key + voice set 2026-12-11)
const S = '.venv/Scripts/python -m studio'
const RUN = 'Run from the repo root (the session working directory) in Git Bash with PYTHONIOENCODING=utf-8.'
const REND = {
  type: 'object',
  properties: { verify_ok: { type: 'boolean' }, minutes: { type: 'number' }, sheets: { type: 'array', items: { type: 'string' } }, tail: { type: 'string' } },
  required: ['verify_ok', 'sheets', 'tail'],
}
const QA = {
  type: 'object',
  properties: {
    clean: { type: 'boolean' },
    fixed: { type: 'array', items: { type: 'string' } },
    redraw: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, why: { type: 'string' } }, required: ['id', 'why'] } },
  },
  required: ['clean', 'fixed', 'redraw'],
}

let last = null
for (let round = 1; round <= 3; round++) {
  phase('Render')
  last = await agent(
    `${RUN} Run \`${S} status ${slug} --status running --stage render\`, then \`${S} produce ${slug}${dry ? ' --dry' : ''}\`. `
    + 'It takes 5–25 minutes: start it with run_in_background and wait for the completion notice (do not poll). '
    + 'Return verify_ok (the output ends with "verify: OK"), the video minutes, the sheet paths it prints, and its last lines.',
    { label: `render ${round}`, phase: 'Render', schema: REND, effort: 'low' })
  phase('QA')
  const qa = await agent(
    `Slug \`${slug}\`. QA the rendered video like a publisher. Read EVERY image: ${last.sheets.join(', ')} and data/studio/${slug}/upload/${slug}.jpg (the thumbnail). `
    + 'Look for: an empty card or a lone dot where a picture should be, overflowing or overlapping text, a picture that does not match its line '
    + '(e.g. a clip showing the wrong food), a picture with numbers on a number line, the same frame repeated, a broken layout. '
    + `Fix what you can in data/studio/${slug}/beats.json (swap a card, use another asset already in the project, shorten text) and run `
    + `\`${S} check ${slug} beats package\` until OK. Report fixes by line id. Put an asset in "redraw" only when its own SVG is wrong and must be redrawn. `
    + 'Photo-style thumbnail (package.json thumbnail.style "photo"): the red arrow must point at the hero object without covering it or the text; '
    + 'set or adjust thumbnail.arrow_at [x, y] (fractions of the frame, the arrow tip) in package.json, or remove it when the hero needs no pointer. '
    + 'clean = you found nothing to fix. Do not render yourself.',
    { label: `QA ${round}`, phase: 'QA', schema: QA })
  if (qa.redraw.length) {
    phase('Redraw')
    await parallel(qa.redraw.map(r => () => agent(
      `Slug \`${slug}\`. Redraw asset ${r.id} (its brief is in beats.json). QA found: ${r.why}. Preview and fix; write only this SVG.`,
      { label: `redraw ${r.id}`, phase: 'Redraw', agentType: 'econ-illustrator' })))
  }
  log(`round ${round}: verify ${last.verify_ok ? 'OK' : 'FAIL'}, ${qa.fixed.length} fixes, ${qa.redraw.length} redraws`)
  if (last.verify_ok && qa.clean) return { slug, ok: true, rounds: round, minutes: last.minutes }
}
return { slug, ok: false, note: 'still not clean after 3 render rounds', tail: last && last.tail }
