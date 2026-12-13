---
name: lean
description: Entry point for lean work. Sizes a task as S, M or L and routes it through the lean-stack skills and the user's other skills. Use for "/lean <task>", "lean", "schlank umsetzen", "wie gehen wir das an", or at the start of any non-trivial coding task.
compatibility: Routes to reuse-scan, scope-cut, lean-gate, commit-slice and, if installed, ponytail and Matt Pocock's grilling, to-tickets, wayfinder, implement, tdd and handoff. A missing skill is done inline, briefly.
---

# Lean

Routes; it does not replace the skills it names.

## Steps

1. **Size the task** and say it in one line with the reason, e.g. "M: one feature, one repo, one session."
   - **S**: one fix or change, one repo, under about 100 prod lines.
   - **M**: one feature, one session.
   - **L**: several sessions or several repos.
   Done when the size and reason are stated.

2. **Run the route:**
   - **S**: `ponytail`, then `lean-gate`, then `commit-slice`.
   - **M**: `reuse-scan`; grilling if the task is unclear; `scope-cut`; implement (Pocock `implement`/`tdd` if installed) with `commit-slice` after each green step; `lean-gate`.
   - **L**: Pocock `wayfinder` or `to-tickets`, with `reuse-scan` and `scope-cut` per ticket. One ticket = one fresh session (Pocock `handoff`), each then as M.
   Done when the next skill of the route is invoked.

3. **Keep to the rules** on the way:
   - Subtract before you add: delete or reuse first.
   - Migrate callers, then delete the legacy API. No compatibility layers.
   - Grilling: research facts yourself; ask only scope and architecture decisions, 5-8 questions per round.
   - Model per role: search with subagent `lean-stack:lean-scout` (haiku), implement one specified step with `lean-stack:lean-builder` (sonnet); planning, grilling, scope-cut and review stay in this session. For any other subagent pass `model` explicitly. The sheet is `lean-models.md`, overridable at `$LEAN_STACK_HOME/models.md`.
   Done when the route ends with a `lean-gate` report.

## Gotchas

- Re-size when the task grows: an S that passes 100 prod lines becomes M (run `scope-cut`).
- Do not fan out to many subagents for work one search answers.
- Never push; that is the user's call.
