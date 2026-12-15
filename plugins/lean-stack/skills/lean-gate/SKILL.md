---
name: lean-gate
description: Measures a branch diff against the lean rules and fixes what it finds, before push or merge request and at the end of an implementation; also how to commit small while implementing. Use when the user says "lean gate", "before MR", "before push", "vor dem push prüfen", "ist das schlank genug", "zu viel Code?", "klein committen", when the git guard denied a push, or when a review complained about missing reuse, duplicated code, comments, unused config options or oversized commits.
compatibility: Needs python 3.9+ and git. Uses the ponytail-review skill and, if installed, the spec check of Matt Pocock's code-review skill (installed globally as spec-review).
---

# Lean gate

A script counts what is countable, at no token cost; reading comes second, only for what it cannot see.

```
python "${CLAUDE_SKILL_DIR}/scripts/lean_check.py" [BASE] [--budget N] --libs
```

BASE defaults to the branch start. `--libs` also compares with the libraries registered for `reuse-scan`. `--json` gives the full lists.

## Steps

1. **Run the check.** N comes from a `Budget: N prod lines` line in the spec or ticket, if there is one.
   Done when you have the summary line and the findings.

2. **Fix every finding**, deleting or reusing before explaining:
   - *Duplicate block*: call the code it copies (`file:line` after `<-`). A `lib:` hit means the library has it: use it, delete your copy.
   - *Budget / large commit*: cut what the first use does not need.
   - *Comment ratio*: delete comments that restate code; keep the why.
   - *Single-use type*: inline it unless the plan has a second user.
   - *Unset config option*: delete it, or set it in a config file if really needed.
   Keep a finding only with a one-line reason.

3. **Read for what the script misses:** thin wrappers around library classes, a canonical helper that was bypassed, files past 1,000 lines.

4. **One reviewer:** `ponytail-review` on the diff, plus only the spec check of Pocock's `spec-review` if installed.

5. **Re-run and report** the before/after summary line.
   Done when no hard failure is left and every warning is fixed or has its reason.

## Commit as you go

After each green step, not at the end: data/JSON/resources, code with its tests, and docs in separate commits; one concern each, under about 200 added lines. Take prefix and language from `git log -n 30 --format=%s`. Stage by path; for one file with two concerns, `git apply --cached` a partial patch (interactive `add -p` is unavailable). Never commit on main/master without the user's go, never push for the user.

## Hard failures (exit 1)

Budget exceeded by more than 20%, a commit adding over 1,000 prod and test lines (over 400 warns), any duplicate block of added prod code. The git guard runs the same check on every agent `git push` and denies it on a hard failure: fix it here, or tell the user why it stays and let them push.

## Gotchas

- A branch that merged main shows main's commits too: pass BASE (`git merge-base HEAD origin/main`) or rebase.
- Duplicates are 6 normalized lines of at least 100 characters; field lists can match without being worth extracting.
- Single-use types and unset options are heuristics (word counts; Gson/Jackson/Spring annotations only). Reflection, generated code or options set in code look wrong.
- Comment ratio warns only above twice the repo's ratio and at least 12%.
