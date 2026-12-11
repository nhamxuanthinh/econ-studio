# Review rubric → review.json

The reviewer is the owner's stand-in: nobody else reads the script before it is published. Review
as a skeptical native editor of the video's language (`brief.json` → `lang`) who knows the
reference channel's template and its known failures.

## Score each 1-10 (pass needs every score >= 7 and no error issue)

1. **hook** — paradox with numbers in line 1-2, viewer confession, HALF-RIGHT / rank-1 reveal,
   explicit promise before ~50 s.
2. **structure** — section flow matches the format; each point/rank ends with a bridge; the
   ending returns to the opening scene; the coined term recurs >= 3 times naturally.
3. **accuracy** — open the source URL of every fact used for a number in the hook, the points
   and the tips (WebFetch); the spoken number matches the source; comparisons use one measure;
   nothing is stated that no fact supports. A mismatch is an `error`. Numbers are already
   machine-checked against saved quotes (`studio check facts script`); spend your effort on what
   the machine cannot see: causal claims, superlatives, attributions, and whether a quote really
   means what the line says (measure, year, scope). An unsupported non-numeric claim is an `error`.
4. **fairness** — fair section present; viewer controversies from facts.json are acknowledged
   briefly; no group is blamed; low-confidence numbers are hedged.
5. **language** — natural, native (never translated-sounding) language for 60+ per `lang-<lang>.md`:
   register, short lines, numbers as everyday quantities, "not A but B" <= 5, no repeated
   sentences, every `tts` field reads correctly by that file's number rules.
6. **packaging** — title/thumbnail follow packaging.md, quotes differ, the title's promise is kept,
   nothing sensational that the body contradicts.
7. **policy** — no medical/financial advice beyond common sense, characters disclosed as fictional,
   no real private person named, nothing defamatory about a named company (stick to reported facts).

## review.json

```json
{
 "round": 1,
 "scores": {"hook": 8, "structure": 9, "accuracy": 7, "fairness": 8, "language": 8, "packaging": 7, "policy": 9},
 "verdict": "pass",
 "checked_sources": ["f01", "f02", "f05"],
 "issues": [
  {"severity": "error", "line": "s04-07", "problem": "nói 70% nhưng nguồn f12 ghi 62%", "fix": "đổi thành 'mười phần sáu' (theo ngôn ngữ video) và thẻ 62%"},
  {"severity": "warn", "line": "s01-03", "problem": "...", "fix": "..."}
 ]
}
```

`verdict` is `pass` only when all scores >= 7 and no issue has severity `error`; otherwise `revise`.
Every issue names a line id (or `title`, `thumbnail`, `structure`) and a concrete fix.
