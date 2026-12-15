---
name: blast-radius
description: Finds what a change breaks outside its diff: callers in other repos, pinned library versions, wire formats other agents read, config defaults, timing and ordering. Use before merging a change to shared code, a house library, an OPC UA node, an AAS idShort or a message format.
disable-model-invocation: true
---

# Blast radius

Grep stops at the repo edge; this starts there.

## Steps

1. **Read the diff and the commits.** Write one line on what the change does.

2. **Name the safety fact:** the one thing that makes the change safe (for example "the old signature still exists", "no caller passes null"). If you cannot name one, the change is not understood yet.

3. **Search beyond the diff:**
   - Where the symbol lives in the registered house libraries: `python "${CLAUDE_SKILL_DIR}/../reuse-scan/scripts/reuse_index.py" query <symbol>`. The index holds definitions, not callers.
   - Callers in the consumer repos: Grep the sibling repos next to this one (ask the user which ones matter when there are many). Read-only; never check out or change them.
   - Pinned versions of house libraries in `pom.xml`, requirements files and `pyproject.toml`: who stays on the old version, who picks up the new one.
   - Wire formats other agents read: OPC UA node ids, AAS idShorts, message fields, JSON keys, topic names.
   - Config defaults and their readers.
   - Timing and ordering: timeouts, bid deadlines, startup order, retries.

4. **Grade each risk:** *claimed* (someone says so), *read in code* (you saw it at file:line), or *proven by a run*.

5. **Prove the safety fact** with a small script or test that calls the real code, not a copy. If you cannot, mark it "unproven".

6. **Report:**
   - What the change does.
   - The safety fact, with its proof or "unproven".
   - Risks by grade, each with file:line.
   - What was cleared, and how.
   - One check to run before merging.

## Gotchas

- Never invent a caller or an API; cite file:line or leave it out. A missing index entry means "not found", not "none exist".
- Do not paste secrets or tokens that you see in configs.
- Generated code, reflection and string-built node ids hide callers from grep; say so when relevant.
