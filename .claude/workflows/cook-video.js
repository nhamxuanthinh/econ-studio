export const meta = {
  name: 'cook-video',
  description: 'Produce ONE cook-video end to end (recipe → recipe check → script/review → visuals/review → clips → render/QA), then stop for owner approval',
  whenToUse: 'Making the next cooking-tips video (brief.json niche "cook") after the owner approved the previous one. args: {slug, dry}',
  phases: [
    { title: 'Recipe' }, { title: 'Recipe check', detail: 'independent agent opens the sources' }, { title: 'Script' },
    { title: 'Review', detail: 'up to 3 rounds' }, { title: 'Visuals' },
    { title: 'Visual review', detail: 'independent check of beats against lines and recipe' },
    { title: 'Pictures', detail: 'workflow econ-assets' }, { title: 'Render', detail: 'workflow econ-render' }, { title: 'Report' },
  ],
}

const slug = args.slug, dry = args.dry === true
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

phase('Recipe')
await need(await work('cook-recipe', 'Build recipe.json for this dish.', 'recipe', 'recipe', 'Recipe', 'recipe'), 'recipe gate', 'Recipe')
tally('recipe')

phase('Recipe check')
for (let round = 1; round <= 2; round++) {
  const rc = await agent(
    `Slug \`${slug}\`. Independent RECIPE CHECK of data/studio/${slug}/recipe.json (you did not write it). Open every source URL in it; `
    + 'confirm amounts, times and heat against the sources and the servings, that the hidden fix and its reason are supported, '
    + 'and that every food-safety line matches its official source. Do not edit files. '
    + 'pass = nothing a viewer who cooks this tonight would be misled by.',
    { label: `recipe check ${round}`, phase: 'Recipe check', agentType: 'cook-reviewer', schema: VERDICT })
  log(`recipe check ${round}: ${rc.issues.length} issue(s)`)
  if (!rc.issues.length) break
  await need(await work('cook-recipe',
    `An independent recipe check found: ${JSON.stringify(rc.issues)}. Fix each from the sources (or find a better source); never guess.`,
    'recipe', 'recipe', 'Recipe check', `fix recipe ${round}`), 'recipe gate after check', 'Recipe check')
  if (rc.pass) break
}
tally('recipe check')

phase('Script')
await need(await work('cook-scriptwriter', 'Write script.json and package.json.', 'script', 'script package --draft', 'Script', 'script'), 'script gate', 'Script')
tally('script')

phase('Review')
let passed = false
for (let round = 1; round <= 3 && !passed; round++) {
  const rv = await agent(
    `Slug \`${slug}\`. ${RUN} Run \`${S} status ${slug} --status running --stage review\`. Script review round ${round}: write review.json. `
    + `Then run \`${S} check ${slug} review\` and return ok = it printed OK (do not bend the verdict to pass), output = the check output.`,
    { label: `review ${round}`, phase: 'Review', agentType: 'cook-reviewer', schema: DONE })
  passed = !!(rv && rv.ok)
  if (!passed && round < 3)
    await need(await work('cook-scriptwriter', `Revise script.json/package.json from review.json (round ${round}).`,
      'review', 'script package --draft', 'Review', `revise ${round}`), 'script gate after revise', 'Review')
}
if (!passed) await fail('review: 3 rounds without pass', 'Review')
tally('review')

phase('Visuals')
await need(await work('cook-visual-director', 'Write beats.json from the approved script.', 'visuals', 'beats --draft', 'Visuals', 'visuals'), 'beats gate', 'Visuals')
tally('visuals')

phase('Visual review')
for (let round = 1; round <= 2; round++) {
  const vr = await agent(
    `Slug \`${slug}\`. Independent REVIEW of data/studio/${slug}/beats.json against script.json and recipe.json (you did not write it). `
    + 'Rules: .claude/skills/cook-video/references/visual-format.md. Check every line: the background brief/query shows the exact step, '
    + 'state, tool and amount the line says (a "clear broth" line never over a cloudy pot); the background changes when the step changes; '
    + 'cards are in their own places and never two in one place; step tags are short and not the subtitle; ✕ on wrong ways, ○ on right ways; '
    + 'every number on a card is said in the section or is in recipe.json; focus on the reveal and section punchlines (3-8). Do not edit files. '
    + 'pass = nothing a viewer would notice as wrong. Report issues by line id (or asset id) with a concrete fix.',
    { label: `visual review ${round}`, phase: 'Visual review', schema: VERDICT })
  log(`visual review ${round}: ${vr.issues.length} issue(s)`)
  if (!vr.issues.length) break
  await need(await work('cook-visual-director', `An independent review of beats.json found: ${JSON.stringify(vr.issues)}. Apply the fixes (or a better one).`,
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
  + 'duration, the reviewer scores and verdict from review.json, the recipe sources (recipe.json tested), the share of backgrounds that are '
  + 'real video clips, the YouTube CC BY credits count, and whether the voice is still a dry placeholder. Return it as short JSON-like text.',
  { label: 'report', phase: 'Report', effort: 'low' })
tally('report')
log(`${slug} done. STOP: the next video starts only after the owner approves this one.`)
return { slug, report: rep, pictures: pics, render: rend, output_tokens_by_stage: tokens, upload: `data/upload/${slug}/` }
