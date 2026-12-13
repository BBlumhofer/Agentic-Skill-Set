---
name: commit-slice
description: Commits small, in the repo's own convention, after each green step of an implementation. Use when the user says "commit slice", "klein committen", "commit this step", "commit das", or whenever a step of an implementation passes its tests and is not yet committed. Never pushes, never commits on main.
compatibility: Needs git. Interactive git flags (add -p, rebase -i) are not available, so staging is by path or by patch file.
---

# Commit slice

A reviewer rejected a delivery for "far too few small-grained commits": two commits, 27,000 lines. Splitting afterwards is expensive and loses the reasons. So commit while you work, one green step at a time.

## Steps

1. **Learn the convention once per session** (skip if you already did):
   ```
   git log -n 30 --format=%s
   git log -n 30 --shortstat --format=%h
   ```
   Take from it: the subject prefix (e.g. `[ADD]`, `[MOD]`, `[FIX]`, `[DOC]`), the language, the tense, the typical size.
   Done when you can write a subject line that looks like the existing ones.

2. **Check the branch.** `git branch --show-current`. On `main` or `master`, stop and ask for a feature branch unless the user said to commit there. Never push: the git guard hook asks anyway, and pushing is the user's call.

3. **After each green step**, look at what is changed: `git status --short` and `git diff --stat`. Split into commits along these lines:
   - data, JSON, resources and generated files separate from code;
   - tests together with the code they test;
   - docs separate;
   - one concern per commit, target under about 200 changed non-data lines.
   Done when every changed file belongs to exactly one planned commit.

4. **Stage by path** and check it: `git add <paths>`, then `git diff --cached --stat`. If one file holds two concerns, write the part for the first commit as a patch file and apply it with `git apply --cached part.patch` (create it with `git diff -U0 <file>`, keep the hunks you want; delete the patch file afterwards).
   Done when the staged stat shows only the files and size of this commit.

5. **Build and test what is staged** if the repo's checks are quick; otherwise rely on the green step just before. A commit that does not build is wrong even when small. Then `git commit -m "<prefix> <subject>"`: the subject says what the step does in the convention's words, no body unless the reason is not obvious.

6. **Repeat** per step. If a step grows past about 200 lines, cut it earlier next time: the cut belongs in the plan, not in a rewrite at the end.

## Gotchas

- Do not amend or rebase to re-slice at the end; that is the failure this skill prevents. If a commit is already too big, say so in the report and keep going.
- Generated or large data files (e.g. scenario JSON) may exceed the target when they are in their own commit.
- Before staging with `git add -A`, check `git status`: it also picks up build output and local config.
- `lean-gate` flags commits adding over 400 (warning) and over 1,000 (hard) prod and test lines at the end. Aim well below that: about 200.
