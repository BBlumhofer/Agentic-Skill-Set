---
name: interrogate
description: Adversarial review of the branch diff by three reviewers on different models, each in its own worktree, where every defect must be proven by a run. Costs several agent runs and asks for your yes first. Use before a merge request when the change is risky and you want findings with evidence, not opinions.
disable-model-invocation: true
---

# Interrogate

Several reviewers attack the same diff and must prove what they claim. Read-only toward the user's branch; nothing is fixed here.

## Steps

1. **Frame in two lines:** the scope (`git merge-base HEAD <target>` to HEAD, list the changed files) and the intent (what the change is supposed to do).

2. **Cost gate. Spawn nothing before this is answered.** Show a table: agents, model, worktree, task. Default:

   | Agent | Model | Worktree | Task |
   |---|---|---|---|
   | reviewer 1 | opus | yes | find and prove defects |
   | reviewer 2 | sonnet | yes | same |
   | reviewer 3 | haiku | yes | same |

   Add a rough cost guess (about 1-4 USD for opus, 0.3-1 USD for sonnet, under 0.2 USD for haiku on a medium diff; a guess, not a quote). Offer a cheaper variant: sonnet and haiku only. Ask, and wait for a clear yes in chat. Anything else: stop.

3. **Spawn all reviewers in one message**, in the background, with Agent `isolation: "worktree"` and the model set per reviewer. Each prompt contains the scope, the intent and these rules:
   - Find critical defects: wrong behavior, broken contracts, missed edge cases, races, data loss, security.
   - Prove each one by a run: a failing test, a script calling the real code, or a command with its output. Report the exact command and output.
   - Do not edit the user's branch. Work only in your worktree.
   - A finding without a run goes under "unproven".

4. **Rerun every proof yourself** in a clean checkout of the branch before reporting. Drop a finding whose proof does not reproduce, or move it to "unproven".

5. **Report**, ranked by severity: the finding, the file:line, the proof command and its output, and which reviewers found it. Then "unproven" and "dropped (did not reproduce)". Merge duplicates. Do not fix anything; the user decides.

6. Remove the worktrees you no longer need.

## Gotchas

- Reviewers cannot see each other; agreement between models is a signal, a lone finding is not noise.
- A proof that edits shared state (a database, a running OPC UA server) is not allowed; use a local stub.
- Never push, force-push or merge.
