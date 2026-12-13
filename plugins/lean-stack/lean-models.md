Model per role:
- search, inventory, "where is X": subagent `lean-stack:lean-scout` (haiku)
- implement one specified step or ticket: subagent `lean-stack:lean-builder` (sonnet)
- planning, grilling, scope-cut, review: main session
- Generic subagent: pass `model` explicitly; never let search subagents inherit the main session's model.
