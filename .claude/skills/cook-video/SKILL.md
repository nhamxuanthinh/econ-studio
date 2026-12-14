---
name: cook-video
description: Produce upload-ready Korean cooking-tips YouTube videos for viewers 50-70+ (the 오천년의 지혜 template - "stop doing X, do '이것'", one dish per video, 6-10 min) from a dish list or a single dish - recipe from trusted sources, script, review, real cooking clips, ai33 voice, render. Use for "làm video nấu ăn", a list with `niche: cook`, or redoing one cook video's stage.
---

# cook-video: dish list → upload folders

Reference channel: 오천년의 지혜 (@오천년지혜), analysed in `data/analysis/channel-cooking.md`. Market:
`ko` only. Same machinery as econ-video (`studio` CLI: queue, tts, align, render, upload texts); the
niche is set per video in `brief.json` → `"niche": "cook"`, and every `studio check` / `produce`
switches to the cook rules (`studio/cook.py`). Read econ-video's SKILL.md for the shared commands;
this file lists what differs.

## 0. Start

1. A list file → `studio add <file>`: each topic's niche is guessed from its words (`(đoán)` in the
   output); check every guess, and triage unclear topics with the owner before adding them, as in econ-video
   SKILL.md step 0. Force with `--niche cook`, a line
   `niche: cook`, a `[cook]` tag on one topic, or afterwards `studio set-niche <slug> cook`. One dish →
   write it to a one-line .txt in the scratchpad and add that.
2. `studio doctor`: the AI33 key and the Korean voice must be set. `PEXELS_API_KEY` /
   `PIXABAY_API_KEY` matter more here than for econ: backgrounds are real clips.

## Owner rules

- One video, then wait for the owner's approval ("duyệt video N"). Report in Vietnamese, with tokens
  per stage.
- **No self-filmed footage** (owner, 2026-12-15): backgrounds are free-licence real clips (library,
  Pexels, Pixabay, YouTube CC BY), sharp and full-frame; drawings only for stickers or as a last resort.
- **Recipes come from trusted published sources**, at least 2 agreeing; never invented
  (`references/recipe-check.md`).
- No channel logos or watermarks in any picture. Tick "altered or synthetic content" on upload (AI voice).

## Workflow

`cook-video` `{slug, dry}` (`.claude/workflows/cook-video.js`): recipe → independent recipe check →
script → review (3 rounds) → visuals → visual review → pictures (`econ-assets`) → render + QA
(`econ-render`) → report, then STOP. Same `dry` and resume rules as econ-video.

## One video by hand (same order as the workflow)

1. **recipe** — `cook-recipe`. Gate: `studio check <slug> recipe`.
2. **script** — `cook-scriptwriter`. Gate: `studio check <slug> script package --draft`.
3. **review** — `cook-reviewer`; revise with `cook-scriptwriter`. Gate: `studio check <slug> review`.
4. **visuals** — `cook-visual-director`. Gate: `studio check <slug> beats --draft`.
5. **pictures** — `studio assets <slug>`; `econ-footage` for stock (it reads the cook picture rules
   when `niche` is cook), `econ-illustrator` only for stickers. Gate: `studio assets <slug>` and
   `studio check <slug> beats package`.
6. **tts → render** — `studio produce <slug>`; QA every sheet and the thumbnail: the clip matches
   the line, cards do not cover the hands or pot, no logo.
7. **done** — `studio status <slug> --status done --stage done`.

The description and pinned comment are generated from recipe.json (ingredients with everyday
amounts, numbered steps with heat, minutes and cue), the recap lines, the chapters and the A/B question.

## References

`references/`: `recipe-check.md` (recipe.json), `script-format.md` (script.json), `packaging.md`
(package.json), `visual-format.md` (beats.json, cards, picture source), `topic-fit.md` (F1-F5),
`review-rubric.md` (review.json).
