---
name: babysit-mr
description: Drives an open GitLab merge request toward green and ready (conflicts, failing pipeline, review comments) without merging it. Use when the user says "babysit MR", "MR grün machen", "Pipeline fixen", "Review-Kommentare abarbeiten", "CI ist rot", or wants open discussions triaged.
disable-model-invocation: true
---

# Babysit an MR

GitLab access: use the GitLab MCP tools if present; else `glab` if installed; else stop and tell the user to authorize the GitLab plugin with /mcp (or install glab). Never use tokens from files or READMEs.

## Steps

1. **Find the MR** for the current branch.
2. **Read state:** merge conflicts, pipeline status, failed jobs (read each failed job's log down to the first actionable error), unresolved discussions.
3. **Triage in this order:**
   1. *Conflicts:* merge the target branch into the MR branch and follow the `/lean-stack:fix-merge-conflicts` rules. Never rebase a pushed branch: that would need a force push.
   2. *Failing pipeline:* smallest safe fix. Run the failing step locally when possible.
   3. *Review comments:* group as must-fix, question, nit. Fix the clear ones. List questions for the user. Never resolve a discussion that the user or a reviewer should decide.
4. **Round:** make the fixes as small commits (data, code with tests, docs apart), run the tests, then SHOW the user the commits and ask before pushing.
5. **After an approved push,** wait for the pipeline. Check every few minutes with the session's own scheduling if available; do not hammer the API.
6. **Stop** after 3 fix rounds, when a design decision is needed, or when the pipeline is green and no discussion is open.

## Report

Commits pushed (SHAs), pipeline state, open discussions with links.

## Rules

- The yes for a push covers that push only; ask again next round.
- Remove Draft only if the user said so in this run.
- Never merge, force-push, commit on main/master, or bypass hooks (`--no-verify`).
- Do not rewrite history that is already pushed without asking.

## Gotchas

- If the git guard denies a push because of `lean_check` failures, run `/lean-stack:lean-gate`; do not work around it.
- A flaky job is not a fix: re-run once, then report it instead of editing code.
- A failed job log can end in a summary line; the real error is usually earlier.
