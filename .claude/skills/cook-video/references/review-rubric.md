# Review rubric → review.json (cook)

An independent reviewer reads recipe.json, script.json and package.json, opens the recipe's source
URLs and the safety sources, and writes review.json. Edit nothing else.

| score (0-10) | checks |
|---|---|
| recipe | amounts, times, cues match recipe.json and its sources; mechanisms true; nothing invented |
| safety | storage, mould, reheating, raw meat lines match the official source (any error = issue severity error) |
| hook | line 1 restates the title; ban, check-now, confession, promise, stay-reason in the first ~60 s |
| reveal | '이것' hidden until 25-35%, then named with a reason; it is a pantry item |
| steps | numbered, each with an everyday amount and a visual cue; a viewer could cook from audio alone |
| pace | the ban said at most 4 times; no paragraph repeats an earlier one; no padding |
| packaging | title and thumbnail follow packaging.md; the script delivers every promise in the title |
| voice | 50-70+ register, honorifics, short lines, no brand names or health claims |

## review.json

```json
{
 "round": 1,
 "scores": {"recipe": 8, "safety": 9, "hook": 8, "reveal": 7, "steps": 8, "pace": 7, "packaging": 8, "voice": 9},
 "verdict": "pass",
 "checked_sources": ["https://…"],
 "issues": [
  {"severity": "error", "line": "s05-03", "problem": "nói 20분 nhưng recipe ghi 15분", "fix": "đổi thành 15분 (tts 십오 분)"},
  {"severity": "warn", "line": "s02-01", "problem": "…", "fix": "…"}
 ]
}
```

`verdict` is `pass` only when every score >= 7 and no issue has severity `error`; otherwise
`revise`. A follow-up round keeps earlier issues and sets `"status": "resolved"` or `"open"`.
Gate: `studio check <slug> review`.
