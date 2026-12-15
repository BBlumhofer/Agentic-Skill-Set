---
name: correct
description: Turns mistakes that were corrected more than once into structure (types, checks, tests) so they cannot recur. Use when the user says "correct", "immer derselbe Fehler", "wiederkehrende Review-Kommentare", "aus Fehlern lernen", or the same review comment keeps coming back.
disable-model-invocation: true
---

# Correct

## Steps

1. **Collect evidence:** recent commits and reverts, MR review comments (GitLab MCP if available; else `glab`; else ask the user to authorize the plugin with /mcp), the repo's CLAUDE.md/AGENTS.md, and workaround comments in code.
2. **Group into classes.** A class counts only after at least two occurrences. Rank by frequency.
3. **Show the plan first:** per class, the instances and the level you will fix it at. Wait for the user's go.
4. **Fix each class at the highest level that works**, one commit per class, most frequent first:
   1. Architecture or API that makes the mistake impossible.
   2. A type, lint rule, ArchUnit test or CI check whose error message names the fix.
   3. A plain test.
   4. Prose in CLAUDE.md, only as the last resort.
5. **Prove each new check:** check out the old file of a real past instance into a temp dir and run the check against it. It must fail there and pass on the current code.
6. **Update the rule table** in the repo's CLAUDE.md: rule, enforced by (file or check).

Done when every class has a failing-on-old-code proof and a table row.

## Gotchas

- Exceptions need a line-level reason and the user's approval.
- Never commit on main/master; never push without the user's yes for that push.
- One occurrence is an accident, not a class. Leave it.
