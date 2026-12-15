---
name: model-check
description: Creates or maintains a project-local model-checking skill for a protocol or state machine whose broken promise would be costly. Create mode writes the skill; maintain mode re-syncs it after code changes.
disable-model-invocation: true
compatibility: Needs python 3.9+, Java 11+ and tla2tools.jar (see /lean-stack:statechart).
---

# Model check

A model checker explores every ordering of events, which tests rarely do. This skill sets up a repeatable check in the target repo and keeps it honest when the code moves.

## Create

1. **Pick the target**: a place where a broken promise is costly and tests rarely reach, such as concurrency, ordering, retries, state machines, or a protocol between agents (bidding, reservation, OPC UA skill states). State the promise in one sentence.
2. **Pick the cheapest tool.** Default is TLA+ through `/lean-stack:statechart`, which suits event ordering. For a pure data invariant, a property-based test may be enough; say so and stop there.
3. **Write the spec** with `/lean-stack:statechart`, from the rules as they should hold, not from the code.
4. **Prove each property can fail.** Run it once on a deliberately broken variant of the spec and confirm TLC reports the violation. A property that never failed proves nothing.
5. **Write the project skill** `.claude/skills/<area>-model/SKILL.md` in the target repo. It states:
   - the promise,
   - the spec and config files,
   - how to run (`tlc_run.py SPEC.tla --config SPEC.cfg --out DIR`),
   - the source files the model covers,
   - the commit it was last synced to.
6. **Show the user** the skill and spec before anything is committed. Never commit on main.

## When the code changed

1. Run the check as it is.
2. Diff the covered files from the sync commit to HEAD: `git diff <sync>..HEAD -- <files>`.
3. Classify each change:
   - **no effect** on the model,
   - **model outdated**: the code now does something the spec does not describe,
   - **promise changed on purpose**: ask the user before touching the promise,
   - **promise may be broken**: treat as a possible bug.
4. Update the model from the code, never from the check result. Fitting the spec to make TLC pass hides bugs.
5. Rerun and re-prove that each property can still fail.
6. Replay any violation against the real code as a test (see statechart).
7. Only verification files change, never product code. Update the sync commit.
8. Report one of: **in-sync**, **updated**, **bug**, **blocked**, with the evidence.

## Gotchas

- Do not model what you cannot name in the code; a model that covers everything is too big to check.
- A green run after a code change is only evidence if the model was re-read against that change.
