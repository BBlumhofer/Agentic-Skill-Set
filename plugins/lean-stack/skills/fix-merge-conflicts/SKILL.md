---
name: fix-merge-conflicts
description: Resolves git merge or rebase conflicts with minimal edits, then builds and tests. Use when the user says "fix merge conflicts", "Merge-Konflikte lösen", "Konflikt auflösen", or a merge, rebase or cherry-pick stopped on conflicts.
disable-model-invocation: true
---

# Fix merge conflicts

1. List conflicted files with `git status` and `git diff --name-only --diff-filter=U`.
2. Resolve each file with the smallest edit that keeps the intent of both sides. No refactors, no reformatting.
3. Regenerate lockfiles with the project's tool, never by hand. Maven has none; for Python use the project's lock tool, if any.
4. Run build and tests.
5. Stage the resolved files by path.
6. Report: files resolved, key choices, build and test result.

Done when `grep -rnE "^(<<<<<<<|=======|>>>>>>>)"` over the resolved files finds nothing.

## Gotchas

- If a conflict needs a product decision (two different behaviours, not two edits), stop and ask.
- Do not push, tag, or continue past the user's go: no `--continue` on a rebase unless asked.
- Never commit on main/master.
