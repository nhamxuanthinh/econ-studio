---
name: econ-video
description: Produce upload-ready economy-explainer YouTube videos for Korean or Japanese seniors (the 얄궂은 경제학 template) from a topic list file (.txt/.md/.docx) or a single topic — research, script, self-review, SVG art, ai33 voice, render. Use for "make videos from this list", resuming the studio queue, or redoing one video's stage.
---

# econ-video: topic list → upload folders

Markets: `ko` (Korea, the proven reference) and `ja` (Japan, an adaptation). Each video carries its
`lang` in `brief.json`; agents read the matching `references/lang-<lang>.md`.

You are the producer. Specialist agents do the heavy work; you dispatch them, run the `studio`
CLI, enforce the gates and keep the queue honest. Every command runs from the repo root (the
folder holding `.claude/`, normally your working directory) as `.venv\Scripts\python -m studio …`
on Windows or `.venv/bin/python -m studio …` on macOS/Linux (written `studio …` below). No `.venv`
yet → set it up first (README → Studio → "Cài trên máy mới").
A video's files live in `data/studio/<slug>/`; its deliverable is `data/upload/<slug>/` (all videos' upload folders side by side, so the owner uploads `data/upload/` in one go).

## 0. Start

0. **Triage every topic before anything is added** (a list, a single topic, or a topic said in
   chat). Read each one and sort it into exactly one bucket:
   - `econ`: a money question about one thing the viewer buys, owns or sees priced, with an "A인데 B"
     paradox (prices, costs, who pays, why a business or product rises or falls). Food prices and
     food companies are econ.
   - `cook`: how to cook, prepare, store or pick a dish or ingredient (recipe, kitchen tip).
   - `unclear`: fits neither niche (pets, gardening, health, history, travel...), or fits only with
     an angle you would have to invent, or the premise may not hold in the video's country (a
     Vietnamese reality such as dirt roads in villages may not be true in Korea or Japan).

   `econ` and `cook` topics go on to step 1. **Do not add an `unclear` topic and do not research it.**
   Ask the owner, in Vietnamese, with AskUserQuestion (several unclear topics → one question each,
   up to 4 per call; more → ask in rounds), naming the topic in the question. Offer concrete choices
   you have worked out, for example:
   - "Làm thành video kinh tế với góc: <a household-money angle you propose, in one line>";
   - "Làm thành video nấu ăn: <the dish/tip it could become>" (only when one exists);
   - "Bỏ đề tài này";
   and the owner can always answer "Other" with their own description. When even the angle is not
   clear, ask instead for a short description: what the video should explain, who it is for, which
   country, and what the viewer should take away. Add the topic only after the answer, with the
   niche and the chosen angle written as a note under it in the list file (`> góc: ...`), so the
   researcher starts from the owner's angle. A topic the owner drops is left out; say so in the report.
1. A list file given → `studio add <file> [--lang ja]`. The file may switch language with a line
   `lang: ja` or tag one item `[ja] topic`; `--lang` is only the default (ko). A single topic →
   write it to a one-line .txt in the scratchpad and add that. `studio queue` shows everything.
   **Niche**: a list may mix economy and cooking topics. `studio add` guesses each topic's niche from
   its words and prints `[ko/cook (đoán)]`. Before adding, read every topic yourself: a dish, recipe,
   cooking or kitchen tip is `cook` (`cook-video` skill, Korean only); an economy question is `econ`
   (a price, company or market topic about food is still econ: "김치 가격이 오른 이유"). Tag topics
   the guess would miss with `[cook]` / `[econ]` in the file, or fix after adding with
   `studio set-niche <slug> econ|cook`. Tell the owner which niche each topic got.
2. `studio doctor`. It must show the AI33 key and a voice id for every language in the queue.
   Missing → tell the user the exact `.env` lines (`AI33_API_KEY=…`, `STUDIO_VOICE_ID_KO=…` /
   `STUDIO_VOICE_ID_JA=…` from `studio voices --lang <code>`, optional `STUDIO_CHANNEL_NAME_KO=…` /
   `_JA=…`) and stop.

## Owner rules (standing; they override the steps below)

- **One video, then wait.** Finish one video completely (through render QA and `done`), report it,
  then stop. Start the next video only after the owner explicitly approves the finished one
  ("duyệt video N"). Approving a rule, a fix or a feature is not approving a video.
- **Work end to end alone.** Take a video from the list item to the upload folder without asking
  the owner for intermediate decisions; decide yourself and report what you decided.
- **Voice:** ai33 is on (key and Korean voice in `.env`); new videos get the real voice, and the
  voice decides the video's length. After `studio tts`, read its "canh câu" line, the
  transcript-matched count and any "ai33 bỏ không đọc" warning (a skipped line: delete that
  section's wav in `audio/` and rerun `tts`). Every report lists the videos still on a dry voice;
  re-voice old ones (`studio voice-all`) only when the owner asks.
- **Report** in Vietnamese. Besides section 3's items, give the tokens the video cost: the sum of
  every agent's tokens for that video (research, script, reviews, visuals, footage, drawing),
  broken down by stage.
- **Pictures** follow `references/picture-source.md`: real footage and photos first (mix target
  70–85% real, drawings fill the gaps; owner's choice 2026-12-12, footage-first like 숨은 설계), any country, free licenses only (YouTube only CC BY,
  clips under 6 s), every download filed in the shared library and reused from it.
- **No channel logos:** never use a clip or still that shows a channel logo or watermark (faint
  ones too); crop it off when it sits at an edge, else pick another (`references/picture-source.md`).
- **Comparisons show both things:** a `vs` card whose two sides can be seen gets a picture per side.
- **Sharp clip windows** (`clip` card) wherever seeing the real scene is the point: 8–14 per
  video, never on consecutive lines.
- **Focus screens** (`focus` card): the punchline of each section alone on a dark screen, key word
  in gold, 6–12 per video (`references/visual-format.md`).

## 1. Loop

`studio next` → produce that video (section 2) → report it → stop and wait for the owner's
approval (Owner rules) → then the next, until `next` prints `{}`. Videos run one at
a time. Before each stage run `studio status <slug> --status running --stage <stage>`; a video whose
stage is already past resumes there. A stage that still fails after its retry budget →
`studio status <slug> --status failed --error "<why>"` and move to the next video.

## Workflows (the fixed, repeatable path)

Section 2 is also saved as workflows in `.claude/workflows/`; prefer them when the owner has asked
for workflows. Each takes `args`:
- `econ-video` `{slug, dry}` — one whole video, gates included, ends with a report and STOPS.
  Independent reviewers (never the agent that did the work) check three more steps: facts against
  their sources after research, beats against the lines and owner rules after visuals, and every
  picture before render (inside `econ-assets`); each finding goes back to the right agent to fix.
  Before it: `studio add` / `studio next` to get the slug; after it: report to the owner, wait.
- `econ-assets` `{slug}` — only the pictures stage (footage + drawings + gate).
- `econ-render` `{slug, dry}` — only render + sheet QA + fixes, up to 3 rounds.
`dry` defaults to false (real ai33 voice); pass `dry: true` only for a quick test render. A workflow that throws has
marked the video failed; read its error, fix, and resume with `resumeFromRunId`.

## 2. One video

Each stage ends on its gate. Pass the slug in every agent prompt; agents know their references.

1. **research** — dispatch `econ-researcher`. Gate: `studio check <slug> facts` OK — every fact
   carries a verbatim quote found in the page saved under `sources/`, or is a derived fact the
   gate recomputes. Never waive this gate; a fact that cannot be verified is dropped. Paradox not
   confirmed → mark failed with the researcher's reason (a video without a real paradox is the one
   thing the template cannot rescue).
2. **script** — dispatch `econ-scriptwriter`. Gate: `studio check <slug> script package --draft` OK.
3. **review** — dispatch `econ-reviewer`. `verdict: revise` → dispatch `econ-scriptwriter` again (it
   reads review.json) → `econ-reviewer` again. Budget: 3 rounds. Gate: `studio check <slug> review` OK.
4. **visuals** — dispatch `econ-visual-director`. Gate: `studio check <slug> beats --draft` OK.
5. **illustrate** — `studio assets <slug>` lists `missing_stock` and `missing_draw`.
   - `missing_stock`: dispatch `econ-footage` in batches of ~10 (up to 3 in parallel). No stock key
     in `studio doctor` → treat them all as draw. Ids it reports as no-match → set their
     `source` to `draw` in beats.json.
   - `missing_draw`: batches of ~12 (each character's poses together, thumbnail art in its own
     batch), one `econ-illustrator` per batch, up to 4 in parallel.
   Run footage first, then the draw batches (they include footage's fallbacks). Gate: `studio assets <slug>` exits 0
   and `studio check <slug> beats package` OK.
6. **tts** — `studio tts <slug>` (ai33, a few minutes; reruns reuse finished tasks, never pay twice).
7. **render** — `studio produce <slug>`. It renders frames, video, thumbnail, upload texts,
   `data/upload/<slug>/media.html` (every licensed real photo/clip shown in a card, not backgrounds, with
   timestamps, lines and credits; `studio media-list <slug>` rebuilds it alone) and prints QA sheet paths. Look at every sheet and at the thumbnail `upload/<slug>.jpg` (Read the images).
   Fix what you see: overflowing or overlapping text, an empty or wrong card, a picture that does
   not match its line, the same frame repeated, and any real picture that breaks
   `references/picture-source.md` (foreign text, a face in a story role, a readable price behind a
   number line). Fix in beats.json (or re-dispatch the footage agent
   or an illustrator for a bad asset), then `studio produce <slug>` again; unchanged frames are cached. Gate: `verify: OK`
   and sheets that you would publish.
8. **done** — `studio status <slug> --status done --stage done`.

## 3. Report

After the loop, report per video: title, duration, the upload folder path, the reviewer's scores,
and anything the owner should know (failed videos with reasons, low-confidence facts, assets you
reinterpreted). Upload folders hold: `<slug>.mp4` (e.g. `03-ko.mp4`), `<slug>.jpg` (thumbnail), `title.txt`, `description.txt`,
`tags.txt`, `pinned_comment.txt`, `<slug>_script.txt` (the narration exactly as voiced), `<slug>_script_vi.txt` (script lines + Vietnamese), `<slug>_kich_ban_goc.md` (the original script.json, readable: sections, characters, sources per line), `upload.json`, `media.html`. Give the owner the `media.html` path
and how many real clips and photos it lists. On YouTube the owner ticks "altered or synthetic
content" because the voice is AI.

## Agent hand-offs

Agents may only write JSON/SVG into the project folder. If an agent returns file content as text
instead of writing it, save it yourself verbatim. Never accept a stage on an agent's word: the
`studio check` gate decides.
