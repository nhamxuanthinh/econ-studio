export const meta = {
  name: 'econ-video',
  description: 'Produce ONE econ-video end to end (research → fact check → script/review → visuals/review → pictures → render/QA), then stop for owner approval',
  whenToUse: 'Making the next econ-video after the owner approved the previous one. args: {slug, dry}',
  phases: [
    { title: 'Research' }, { title: 'Fact check', detail: 'independent agent opens the sources' }, { title: 'Script' },
    { title: 'Review', detail: 'up to 3 rounds' }, { title: 'Visuals' },
    { title: 'Visual review', detail: 'independent check of beats against lines and owner rules' },
    { title: 'Pictures', detail: 'workflow econ-assets' }, { title: 'Render', detail: 'workflow econ-render' }, { title: 'Report' },
  ],
}

const slug = args.slug, dry = args.dry === true   // ai33 voice by default (key + voice set 2026-12-11)
const S = '.venv/Scripts/python -m studio'
const RUN = 'Run studio commands from the repo root (the session working directory) in Git Bash with PYTHONIOENCODING=utf-8.'
const DONE = { type: 'object', properties: { ok: { type: 'boolean' }, output: { type: 'string' } }, required: ['ok', 'output'] }
const VERDICT = {
  type: 'object',
  properties: {
    pass: { type: 'boolean' },
    issues: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' } }, required: ['id', 'problem', 'fix'] } },
  },
  required: ['pass', 'issues'],
}
const tokens = {}
let mark = budget.spent()
const tally = (k) => { const now = budget.spent(); tokens[k] = (tokens[k] || 0) + now - mark; mark = now }

// A stage agent runs its own gate: it sets the stage, does the work, then runs `studio check` and
// fixes until it prints OK. No separate gate agents.
const work = (type, task, stage, check, ph, label) => agent(
  `Slug \`${slug}\`. ${RUN} First run \`${S} status ${slug} --status running --stage ${stage}\`. ${task} `
  + `Before you finish, run \`${S} check ${slug} ${check}\` and fix your output until every part prints OK. `
  + 'Return ok (true only if the last check printed OK for every part) and that check output verbatim.',
  { label, phase: ph, agentType: type, schema: DONE })
const fail = async (why, ph) => {
  await agent(`${RUN} Run \`${S} status ${slug} --status failed --error "${why}"\`.`, { label: 'mark failed', phase: ph, effort: 'low' })
  throw new Error(`${slug}: ${why}`)
}
const need = async (r, why, ph) => { if (!r || !r.ok) await fail(`${why}: ${r ? r.output.slice(0, 300) : 'agent died'}`, ph) }

phase('Research')
await need(await work('econ-researcher', 'Research this topic and write facts.json.', 'research', 'facts', 'Research', 'research'), 'research gate', 'Research')
tally('research')

phase('Fact check')
for (let round = 1; round <= 2; round++) {
  const fc = await agent(
    `Slug \`${slug}\`. Independent FACT CHECK of data/studio/${slug}/facts.json (you did not write it). Open the source URL of every fact `
    + 'that carries a number or a named claim and of the paradox; confirm the value, unit, date and who said it match the source. '
    + 'A fact fails if the source does not say it, says a different number/date, is unreachable with no other source, or is a rumour stated as fact. '
    + 'Do not edit files. pass = no failing fact that the paradox or a likely on-screen number depends on.',
    { label: `fact check ${round}`, phase: 'Fact check', agentType: 'econ-reviewer', schema: VERDICT })
  log(`fact check ${round}: ${fc.issues.length} issue(s)`)
  if (!fc.issues.length) break
  await need(await work('econ-researcher',
    `An independent fact check found these problems in facts.json: ${JSON.stringify(fc.issues)}. Fix each: correct it from the source, `
    + 'find a better source, lower confidence with a note, or drop the fact. Keep ids stable.',
    'research', 'facts', 'Fact check', `fix facts ${round}`), 'facts gate after fact check', 'Fact check')
  if (fc.pass) break
}
tally('fact check')

phase('Script')
await need(await work('econ-scriptwriter', 'Write script.json and package.json.', 'script', 'script package --draft', 'Script', 'script'), 'script gate', 'Script')
tally('script')

phase('Review')
let passed = false
for (let round = 1; round <= 3 && !passed; round++) {
  const rv = await agent(
    `Slug \`${slug}\`. ${RUN} Run \`${S} status ${slug} --status running --stage review\`. Review round ${round}: write review.json. `
    + `Then run \`${S} check ${slug} review\` and return ok = it printed OK (do not bend the verdict to pass), output = the check output.`,
    { label: `review ${round}`, phase: 'Review', agentType: 'econ-reviewer', schema: DONE })
  passed = !!(rv && rv.ok)
  if (!passed && round < 3)
    await need(await work('econ-scriptwriter', `Revise script.json/package.json from review.json (round ${round}).`,
      'review', 'script package --draft', 'Review', `revise ${round}`), 'script gate after revise', 'Review')
}
if (!passed) await fail('review: 3 rounds without pass', 'Review')
tally('review')

phase('Visuals')
await need(await work('econ-visual-director', 'Write beats.json from the approved script.', 'visuals', 'beats --draft', 'Visuals', 'visuals'), 'beats gate', 'Visuals')
tally('visuals')

phase('Visual review')
for (let round = 1; round <= 2; round++) {
  const vr = await agent(
    `Slug \`${slug}\`. Independent REVIEW of data/studio/${slug}/beats.json against script.json (you did not write it). `
    + 'Rules: .claude/skills/econ-video/references/visual-format.md and picture-source.md, plus the owner rules in .claude/skills/econ-video/SKILL.md. '
    + 'Check every line: the card says what the line says (number, unit, direction, who); a vs card whose two sides can be seen has a picture per side; '
    + 'clip cards 8–14 per video, alone in their beat, never on consecutive lines, on lines where seeing the real scene is the point; '
    + 'focus cards (dark full-screen phrase, key word in [ ]) on the punchline of each section, 6–12 per video, short and not a copy of the subtitle; '
    + 'number lines use only drawn or "plain" pictures; asset briefs and source (stock vs draw) are sensible and aim at the 70–85% real target (real polaroids, stickers and clips wherever a camera could film it); '
    + 'no long stretch of the same card type; no card repeats the subtitle word for word. Do not edit files. '
    + 'pass = nothing a viewer would notice as wrong. Report issues by line id (or asset id) with a concrete fix.',
    { label: `visual review ${round}`, phase: 'Visual review', schema: VERDICT })
  log(`visual review ${round}: ${vr.issues.length} issue(s)`)
  if (!vr.issues.length) break
  await need(await work('econ-visual-director', `An independent review of beats.json found: ${JSON.stringify(vr.issues)}. Apply the fixes (or a better one).`,
    'visuals', 'beats --draft', 'Visual review', `fix beats ${round}`), 'beats gate after review', 'Visual review')
  if (vr.pass) break
}
tally('visual review')

phase('Pictures')
const pics = await workflow('econ-assets', { slug })
tally('pictures')

phase('Render')
const rend = await workflow('econ-render', { slug, dry })
tally('render')
if (!rend.ok) await fail(rend.note || 'render not clean', 'Render')

phase('Report')
const rep = await agent(
  `${RUN} Run \`${S} status ${slug} --status done --stage done\`. Then collect for the owner's report: title (data/upload/${slug}/title.txt), `
  + 'duration, the reviewer scores and verdict from review.json, low-confidence facts from facts.json, the share of real pictures '
  + '(stock assets / all used assets in beats.json), the YouTube CC BY credits count, and (from `studio queue` and each upload) '
  + 'which videos still have a dry placeholder voice. Return it as short JSON-like text.',
  { label: 'report', phase: 'Report', effort: 'low' })
tally('report')
log(`${slug} done. STOP: the next video starts only after the owner approves this one.`)
return { slug, report: rep, pictures: pics, render: rend, output_tokens_by_stage: tokens, upload: `data/upload/${slug}/` }
