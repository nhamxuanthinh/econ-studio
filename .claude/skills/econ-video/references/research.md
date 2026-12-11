# Research → facts.json

The video stands on one **paradox** backed by numbers: two true facts that seem to contradict
("consumption falls, yet the price rises"; "record exports, yet domestic farms shrink"). The script
explains the paradox with three causes. Research exists to (1) confirm the paradox, (2) supply the
numbers for every cause, (3) map what viewers already believe, including controversies.

## Procedure

1. Read `brief.json` (topic, notes, `lang`) and `lang-<lang>.md` → Research sources. Restate the
   candidate paradox in one sentence in the video's language.
2. Search the target country's sources first, in its language (the lang file lists them). Prefer
   items published in the last 12 months. The paradox and numbers must be about that country.
   Read each page you cite (WebFetch); a search snippet is not a source.
3. Confirm or break the paradox. If the numbers do not support it, look for the nearest supported
   paradox on the same object. If none exists, set `paradox.confirmed: false` and say why.
4. Collect **>= 25 facts**: the paradox pair, history (dates), 3 causes with numbers each, a
   comparison abroad, the "other side" (who benefits / who is doing fine), a worry for the future,
   facts behind 3 practical tips, and 2-3 concrete everyday conversions (cups, football pitches,
   apartment floors).
5. Collect **viewer beliefs**: read the top comments of 2-3 popular YouTube videos or news
   comments on the topic in the target country (where: lang file). List the controversies viewers raise (China imports, scandals, safety).
   The script mentions each briefly; leaving them out handed the comment section to angry viewers
   in the reference channel (the salt video's top comments were all about what it skipped).
6. Write `facts.json`, then run `python -m studio check <slug> facts` until it prints `facts: OK`.

## facts.json

```json
{
 "paradox": {"statement": "우유 소비는 줄었는데 우유값은 올랐다 (ngôn ngữ của video)", "confirmed": true, "evidence": ["f01", "f02"]},
 "angle_note": "1-2 câu tiếng Việt: góc kể đề xuất và vì sao người 60+ quan tâm",
 "facts": [
  {"id": "f01", "claim": "1인당 흰우유 소비량은 2025년 26.2kg으로 10년 새 18% 줄었다",
   "claim_vi": "...", "value": "26.2", "unit": "kg", "as_of": "2025",
   "source": {"outlet": "농민신문", "title": "기사 제목", "url": "https://...", "published": "2026-03-04"},
   "confidence": "high", "note": "định nghĩa / phạm vi đo nếu dễ hiểu sai"}
 ],
 "controversies": [{"topic": "중국산 혼입 의혹", "what_viewers_believe": "...", "fact_ids": ["f19"],
                    "handle": "nói ngắn 1-2 câu ở đoạn fair, dẫn nguồn"}],
 "seasonal_hook": "vì sao đề tài này hợp tuần này/tháng này (mùa, ngày lễ, tin mới)"
}
```

Rules for facts:
- `claim` (in the video's language) holds the number exactly as the source states it; `value` is
  that number alone.
- Retail vs farm-gate, nominal vs real, survey vs census: write which one in `note`. Mixing two
  measures in one comparison was the reference channel's main accuracy flaw.
- `confidence: low` facts may appear in research but the script cites them only with a hedge
  (hedge words in the lang file).
