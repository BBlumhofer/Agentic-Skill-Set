---
name: make-mr-easy-to-review
description: Checks a GitLab merge request, or the current branch before its first push, for review friendliness (commit structure, size, generated files, description) and proposes a plan to fix it. Use when the user says "make MR easy to review", "MR reviewbar machen", "Commits aufräumen", "MR-Beschreibung schreiben", or the diff feels too big.
disable-model-invocation: true
---

# Make an MR easy to review

GitLab access: use the GitLab MCP tools if present; else `glab` if installed; else tell the user to authorize the GitLab plugin with /mcp. Never use tokens from files.

## Steps

1. **Inspect:** commits (`git log BASE..HEAD --stat`), added lines per commit and per path, generated files, and the current MR description.
2. **List problems:** mixed concerns in one commit, huge commits (over 400 added lines warns in `lean_check`), generated files mixed with logic, a description without risk.
3. **Propose a plan before touching history.** Good order: data/schema, core logic, wiring, tests, docs. Recommend a split into several MRs when the diff is too large. Wait for the user's yes.
4. **Apply the plan:**
   - Not pushed yet: rewrite locally (reset and recommit by path, `git apply --cached` for partial files).
   - Already pushed: rewriting needs the user's explicit yes, and a force push is out of the question. Instead propose a new branch with clean history and a new MR, or keep history and fix only the description.
5. **Prove nothing changed:** `git rev-parse HEAD^{tree}` before and after must be equal.
6. **Write the description:**
   - TL;DR (2 lines)
   - What changed, by area
   - Risk and how it was tested
   - What reviewers should look at first
   - Out of scope

Push only after the user's explicit yes in chat for that push.

## Gotchas

- Never hide a behaviour change in a cleanup or rename commit.
- Moves and renames go in their own commit, so reviewers can skim them.
- Never commit on main/master; never bypass hooks.
