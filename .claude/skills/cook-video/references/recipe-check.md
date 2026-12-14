# Recipe check → recipe.json (cook)

Replaces econ research. The viewer will cook this tonight; a wrong amount or time costs trust and
can cost a meal. Food safety errors are not acceptable. Gate: `studio check <slug> recipe`.

## Where a recipe comes from

No self-filming and no test kitchen (owner, 2026-12-15), so every recipe is **taken from trusted
published recipes**, cross-checked, never invented:
- 농촌진흥청 농식품올바로 (koreanfood.rda.go.kr), 식품의약품안전처 (mfds.go.kr, 식품안전나라),
  established broadcaster recipe pages (KBS/MBC/EBS 요리 프로그램), well-known cookbook authors' sites,
  만개의레시피 only when 2+ independent recipes agree.
- At least 2 sources agree on amounts and times; where they differ, take the safer/common value.
- `tested` holds the URL(s) used (or `cooked YYYY-MM-DD` if the owner ever cooks it).

## recipe.json

```json
{
  "dish": "소고기무국",
  "servings": 4,
  "fix": {"name": "끓는 물에 바로 넣기", "kind": "method", "why": "끓는 물에 넣으면 핏물이 거품으로 떠올라 한 번에 걷힌다"},
  "ingredients": [{"name": "국거리 양지", "amount": "500g", "everyday": "한 근이 조금 안 되게"},
                  {"name": "무", "amount": "600g", "everyday": "중간 크기 무 3분의 1 토막"}],
  "steps": [{"n": 1, "do": "물 1.5L를 센 불에 끓인다", "heat": "센 불", "minutes": 5},
            {"n": 2, "do": "양지를 넣고 거품을 한 번 걷은 뒤 뚜껑 덮어 끓인다", "heat": "중불", "minutes": 15, "cue": "거품이 부글부글 올라오면 걷기"}],
  "myths": [{"claim": "양지는 볶아야 국물이 진하다", "answer": "…", "source": "https://…"}],
  "safety": [{"line": "냉장 보관은 3일 안에", "source": "https://www.foodsafetykorea.go.kr/…"}],
  "tested": "https://koreanfood.rda.go.kr/… ; https://…",
  "topic_fit": {"scores": {"F1": 5, "F2": 4, "F3": 4, "F4": 4, "F5": 3}, "why": "…"}
}
```

`fix.kind`: `ingredient` (one pantry item: 쌀, 설탕, 다시마, 들기름, 술) or `method` (one order or
technique change). `everyday` is the spoken equivalent; the script says both.

## What the gate checks (and the agent must also check by reading)

1. **Sourced**: `tested` has URLs (or a cook date). Every `safety` line has an official URL.
2. **Amounts add up** for `servings`; the "two people" extra halves everything.
3. **Times add up**: the title's minutes are not less than the sum of `steps[].minutes`.
4. **Visual cues**: at least one step tells when it is done by sight or touch.
5. **Mechanisms are true** (`fix.why`, `myths`); cite a source beyond kitchen common sense. Known
   traps: heating perilla oil (들기름) hard (smoke point, rancidity), soaking dried fish too long,
   salting vegetables, washing raw chicken.
6. **Safety**: storage days, mould (= throw the whole item), reheating, raw meat handling come from
   식약처 / official guidance only.
7. **Topic fit**: `topic_fit.scores` F1-F5 from `topic-fit.md`, total >= 16, none = 1.
8. **Numbers**: every number the script says or a card shows must appear in recipe.json (the script
   gate enforces it), so put every amount, time and equivalent here first.
