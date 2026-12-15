---
name: arena
description: Several candidates for the same artifact (a design, a function, a spec) built in parallel on different models, judged against a rubric, then combined into one verified result. Costs several agent runs and asks for your yes first. Use when a design choice matters and one attempt may be a local optimum.
disable-model-invocation: true
---

# Arena

N candidates, one judge, one result.

## Steps

1. **Frame the artifact** in a few lines (what it is, inputs, constraints, where it lives) and a **rubric of 3-6 items** (for example: correctness against the spec, reuse of existing code, size, testability, fit with the house libraries). Show both to the user.

2. **Cost gate. Spawn nothing before this is answered.** Show a table: agents, model, worktree, task. Default:

   | Agent | Model | Worktree | Task |
   |---|---|---|---|
   | runner 1 | opus | yes | build the candidate |
   | runner 2 | sonnet | yes | build the candidate |
   | judge | fable | no, read-only | score against the rubric |

   Rough cost guess: about 1-4 USD per opus or fable run, 0.3-1 USD per sonnet run, under 0.2 USD per haiku run on a medium task; a guess. The judge must be a model that is not among the runners (no self-preference) and should not be weaker than the best runner. Offer a cheaper variant: runners sonnet and haiku, judge opus. Wait for a clear yes in chat; otherwise stop.

3. **Spawn all runners in one message**, in the background, each with Agent `isolation: "worktree"`, with identical prompts: the artifact, the rubric, and "commit on your branch and return the SHA and a summary".

4. **Judge.** Give the read-only judge the rubric and the candidate paths or SHAs. It scores each candidate per rubric item with evidence (file:line, a command it ran), and names a winner.

5. **Pick a base.** Take the winner. From each other candidate graft at most one or two ideas, by hand, only when the rubric says they are better. Say what you took and why.

6. **Verify** the combined result: run its tests or the artifact itself. Done when the run is green; report the output.

7. **Clean up** the worktrees and temporary branches. Report the scores, the base, the grafts and the verification.

## Gotchas

- Identical prompts keep the comparison fair; do not hint at a preferred solution.
- Do not average candidates into a blend; a base plus a few grafts stays coherent.
- Never push, force-push or merge.
