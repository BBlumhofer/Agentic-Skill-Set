---
name: scope-cut
disable-model-invocation: true
description: Cuts a spec down to what the first use needs and sets a prod-line budget, after grilling or a spec draft and before tickets or implementation. Use when the user says "scope cut", "umfang kürzen", "was brauchen wir wirklich", "zu groß", "budget", "was können wir weglassen", or when a spec lists features nobody asked for.
compatibility: Needs git. Works with reuse-scan; the budget line is read by lean-gate.
---

# Scope cut

Sessions build everything the spec mentions, including blocks nobody needs for the first use. Every kept block costs lines, tests and review. Cut before code exists, when cutting is free.

## Steps

1. **List the blocks** of the spec: features, classes, endpoints, config options, message types, one line each. Run `reuse-scan` first if it has not run: a reused block costs about 0 lines.
   Done when every block has a reuse decision (reuse or new).

2. **Estimate prod lines per new block by measuring the repo**, not by guessing:
   - closest existing thing of the same kind: `wc -l path/to/SimilarClass.java`;
   - a whole area: `git ls-files src/main | xargs wc -l | tail -1` (prod) and the same for `src/test` (tests ratio);
   - typical size of one feature: `git log -n 20 --shortstat --format=%h -- <dir>`.
   Use prod lines only; take the house style (comments, tests) from the neighbours.
   Done when every new block has a number and the neighbour it is based on.

3. **Present the table** and propose a cut for every "no":

   | Block | Reuse | Est. prod lines | Needed for first use? |
   |---|---|---|---|
   | send bid message | `Bidder.send` | 0 | yes |
   | retry with backoff | new | 80 | no |

   Ask the user only about cuts that change scope, batched, 5-8 questions per round. Decide technical cuts yourself.
   Done when every "no" is confirmed cut or moved back to "yes" by the user.

4. **Write into the spec**: an **Out of scope** list (the confirmed cuts, one line each) and one line per spec or ticket:
   ```
   Budget: <N> prod lines
   ```
   N = sum of the kept blocks + about 20%. `lean-gate` reads this line.
   Done when the budget line and the confirmed Out-of-scope list are in the spec.

## Gotchas

- "Needed for first use" means the first real user or caller, not the first demo. Ask what happens if the block is missing.
- Tests, docs and data files do not count toward the budget; `lean_check` counts prod lines only.
- Do not cut what a reused block already provides or what a later ticket needs to compile; mark those "yes (dependency)".
- A budget above the size of the closest comparable feature is a smell: justify it or recheck step 1.
