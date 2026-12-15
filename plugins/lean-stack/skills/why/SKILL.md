---
name: why
description: Explains why code is the way it is, from commits and merge requests. Use for "why is this like this", "warum ist das so", "wieso wurde das so gemacht", "was war der Grund".
---

# Why

Answer from the record, not from guesses.

1. **Find the commits** that introduced and later changed the target: `git log -S<text>` or `-G<regex>`, `git log -L :<function>:<file>` for a function, `git blame -w -C` for given lines.
2. **Read their messages** in full, plus any issue or MR numbers they mention.
3. **Read the MR discussion** when a GitLab MR is referenced and the GitLab MCP tools are available (they need `/mcp` authorization). Otherwise say the MR was not read.
4. **Answer** with commit hashes and the authors' own words, kept short. Mark your own conclusions as inference. End with what the record does not answer.

"How does it work" questions are not this skill: read the code.

## Gotchas

- A squash or "fix" commit often hides the real reason; check the commits before it on the branch.
- Blame points to the last reformat unless you pass `-w -C`.
