export const meta = {
  name: 'econ-video',
  description: 'Produce ONE econ-video end to end (research → script → review → visuals → pictures → render/QA), then stop for owner approval',
  whenToUse: 'Making the next econ-video after the owner approved the previous one. args: {slug, dry}',
  phases: [
    { title: 'Research' }, { title: 'Script' }, { title: 'Review', detail: 'up to 3 rounds' }, { title: 'Visuals' },
    { title: 'Pictures', detail: 'workflow econ-assets' }, { title: 'Render', detail: 'workflow econ-render' }, { title: 'Report' },
  ],
}

const slug = args.slug, dry = args.dry !== false
const S = '.venv/Scripts/python -m studio'
const RUN = 'Run from the repo root (the session working directory) in Git Bash with PYTHONIOENCODING=utf-8.'
const GATE = { type: 'object', properties: { ok: { type: 'boolean' }, output: { type: 'string' } }, required: ['ok', 'output'] }
const tokens = {}
let mark = budget.spent()
const tally = (k) => { const now = budget.spent(); tokens[k] = (tokens[k] || 0) + now - mark; mark = now }
const gate = (stage, what, ph) => agent(
  `${RUN} Run \`${S} status ${slug} --status running --stage ${stage}\` then \`${S} check ${slug} ${what}\`. ok = every part prints OK. output = the check output verbatim.`,
  { label: `gate ${stage}`, phase: ph, schema: GATE, effort: 'low' })
const must = async (stage, what, ph) => {
  const g = await gate(stage, what, ph)
  if (!g.ok) {
    await agent(`${RUN} Run \`${S} status ${slug} --status failed --error "${stage} gate"\`.`, { label: 'mark failed', phase: ph, effort: 'low' })
    throw new Error(`${slug} ${stage} gate failed: ${g.output}`)
  }
}

phase('Research')
await agent(`Slug \`${slug}\`. Research this topic and write facts.json.`, { label: 'research', phase: 'Research', agentType: 'econ-researcher' })
await must('research', 'facts', 'Research')
tally('research')

phase('Script')
await agent(`Slug \`${slug}\`. Write script.json and package.json.`, { label: 'script', phase: 'Script', agentType: 'econ-scriptwriter' })
await must('script', 'script package --draft', 'Script')
tally('script')

phase('Review')
let passed = false
for (let round = 1; round <= 3 && !passed; round++) {
  await agent(`Slug \`${slug}\`. Review round ${round}: write review.json.`, { label: `review ${round}`, phase: 'Review', agentType: 'econ-reviewer' })
  passed = (await gate('review', 'review', 'Review')).ok
  if (!passed && round < 3) {
    await agent(`Slug \`${slug}\`. Revise script.json/package.json from review.json (round ${round}).`, { label: `revise ${round}`, phase: 'Review', agentType: 'econ-scriptwriter' })
    await must('script', 'script package --draft', 'Review')
  }
}
if (!passed) {
  await agent(`${RUN} Run \`${S} status ${slug} --status failed --error "review: 3 rounds without pass"\`.`, { label: 'mark failed', phase: 'Review', effort: 'low' })
  throw new Error(`${slug}: review did not pass in 3 rounds`)
}
tally('review')

phase('Visuals')
await agent(`Slug \`${slug}\`. Write beats.json from the approved script.`, { label: 'visuals', phase: 'Visuals', agentType: 'econ-visual-director' })
await must('visuals', 'beats --draft', 'Visuals')
tally('visuals')

phase('Pictures')
const pics = await workflow('econ-assets', { slug })
tally('pictures')

phase('Render')
const rend = await workflow('econ-render', { slug, dry })
tally('render')
if (!rend.ok) throw new Error(`${slug}: ${rend.note}`)

phase('Report')
const rep = await agent(
  `${RUN} Run \`${S} status ${slug} --status done --stage done\`. Then collect for the owner's report: title (upload/title.txt), `
  + 'duration, the reviewer scores and verdict from review.json, low-confidence facts from facts.json, the share of real pictures '
  + '(stock assets / all used assets in beats.json), and the YouTube CC BY credits count, and (from `studio queue` and each upload) which videos still have a dry placeholder voice. Return it as short JSON-like text.',
  { label: 'report', phase: 'Report', effort: 'low' })
tally('report')
log(`${slug} done. STOP: the next video starts only after the owner approves this one.`)
return { slug, report: rep, pictures: pics, render: rend, output_tokens_by_stage: tokens, upload: `data/studio/${slug}/upload/` }
