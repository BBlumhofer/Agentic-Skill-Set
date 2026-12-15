---
name: statechart
description: Writes a small TLA+ spec for one protocol or state machine, model-checks it with TLC, turns violations into bug paths replayed against the real code, and draws a Mermaid chart.
disable-model-invocation: true
compatibility: Needs python 3.9+, Java 11+ and tla2tools.jar 1.7.4 (see script).
---

# Statechart

For one protocol or state machine (agent bidding, carrier reservation, OPC UA skill states Idle/Running/Halted, retries after timeouts).

## Steps

1. **Write the spec from the rules as they should hold**, not transpiled from the code. A spec copied from the code can only confirm the code.
   - Each rule is an `INVARIANT`.
   - `Next` is a disjunction of named actions, so traces read well.
   - Add an explicit `Done` (terminal) action, or the deadlock check reports false positives.
   - Keep the state space small: 2 or 3 agents as constants, so charts stay under about 500 states.
   - Use temporal properties (`PROPERTY`) only when the user asks.
   - Work in a scratch folder, not in the repo, unless the user wants the spec kept.
2. **Run TLC**:
   ```
   python "${CLAUDE_SKILL_DIR}/scripts/tlc_run.py" SPEC.tla --config SPEC.cfg --out DIR [--graph]
   ```
   Exit 0 means ok, 1 a property is violated, 2 a setup error. If the jar is missing, the script prints where to get it; it never downloads anything.
3. **Read `DIR/report.md`.** A violation comes as the shortest path to the bug: each step shows the action and the variables that changed. Decide whether the spec or the code is wrong.
4. **Replay each bug path against the real code as a test**: one test per path, following the same action order. A path that cannot be replayed means the spec is wrong; fix the spec.
5. **Draw the chart.** `DIR/chart.mmd` holds a Mermaid diagram of the trace; with `--graph` and no violation, of the whole state graph if it has at most 500 states. Paste it into a note in a mermaid code block (Obsidian renders it).

## Gotchas

- Fix the spec, not the property, when a violation looks odd; check the trace first.
- A passing run with no invariants proves nothing. Check that each invariant can fail (see `/lean-stack:model-check`).
- `-workers 1` and a clean metadir are used so traces are the shortest and runs repeatable.
