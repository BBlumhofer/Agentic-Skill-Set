---
name: create-verification
description: Generates a repo-local end-to-end verify skill (.claude/skills/verify) that starts the system, drives one behaviour and checks the evidence.
disable-model-invocation: true
---

# Create verification

Unit tests do not show that the system works as a whole. This skill writes a repo-local skill that does.

## Steps

1. **Interview the repo.** Find out:
   - what has to be started,
   - how to drive it,
   - what counts as evidence,
   - how runs are isolated (ports, temp dirs, namespaces).
   Read the README, build files and start scripts before asking the user.
2. **Fix a broken startup first**, or stop and report why it fails. A verify skill for a system that does not start is worthless.
3. **Write `.claude/skills/verify/SKILL.md`** in the target repo with these sections:
   - **Launch**: exact commands, and the order.
   - **Health check**: how to know it is up, with a timeout.
   - **Drive**: how to trigger one behaviour.
   - **Evidence**: what to read afterwards and what a pass looks like.
   - **Cleanup**: stop processes and free ports, but copy the evidence out first.
4. **Seed `.claude/skills/verify/features/`** with a `README.md` and 3 to 5 feature files. Each describes one user-visible behaviour: how to trigger it and what evidence proves it.
5. **Run the generated skill once end to end.** Confirm the evidence is still there after cleanup.
6. **Show the user** the result. Never commit on main.

## For the multi-agent system

- **Launch**: the agents plus the OPC UA servers.
- **Drive**: an OPC UA client call (asyncua, or the house library pyuaadapter; find helpers with `/lean-stack:reuse-scan`) or an agent message.
- **Evidence**: OPC UA node values, agent logs, AAS submodel content.

## Gotchas

- Do not install tools. Name what is missing and let the user decide.
- The app's built-in `/run` skill covers a one-off start; this skill is for the repeatable, evidence-producing check.
- Evidence kept only in a temp folder that Cleanup deletes is no evidence.
