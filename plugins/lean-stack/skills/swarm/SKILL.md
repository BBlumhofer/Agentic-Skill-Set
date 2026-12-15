---
name: swarm
description: Fans out several workers on independent slices of work (or a race of the same task) and returns one aggregated report. Costs several agent runs and asks for your yes first. Use when a job splits into parts that touch different files, or when you want the fastest of several attempts.
disable-model-invocation: true
---

# Swarm

Many workers, one report.

## Steps

1. **Write the done predicate** (one checkable sentence, for example "all tests in X pass and Y no longer calls Z") and pick the **shape**:
   - *Slices*: independent parts, one worker each. Workers never touch the same files; slices that would are merged into one worker.
   - *Race*: the same task for each worker, the first good result wins.

2. **Cost gate. Spawn nothing before this is answered.** Show a table: number of workers, model of each, worktree or not, what each does. Default model is sonnet; opus only if the user picks it here. Rough cost guess: 0.3-1 USD per sonnet run, 1-4 USD per opus run on a medium task, times the worker count; a guess. Offer a cheaper variant: fewer workers, or haiku for mechanical slices. Wait for a clear yes in chat; otherwise stop.

3. **Spawn all workers in one message**, in the background, each with its own worktree (Agent `isolation: "worktree"`) and a prompt with: its slice, the done predicate, the files it may touch, and "return your commit SHAs on your branch, or the exact method you used if you made no commit".

4. **Check the returns.** A worker that omits SHAs or its method is respawned once with the same prompt plus that demand. After the second miss, report it as failed.

5. **Aggregate into one report:** per worker what it did (SHAs or method), whether the done predicate holds for its slice, and what is left. For a race, name the winner and why. Run the done predicate yourself on the combined result when the shape is slices.

6. Remove worktrees you no longer need. Leave the branches for the user to merge.

## Gotchas

- Overlapping files cause merge conflicts later; check the slices before spawning.
- Workers must not push, force-push or merge.
- If a slice depends on another's output, it is not a slice; run it after.
