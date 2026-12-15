---
name: show-me-your-work
description: Keeps an append-only decision log (TSV) during a long or unattended run, such as a wayfinder ticket or a lean-builder run, and ends the reply with the decisions you should check. Use when you will not watch the run and want to audit it afterwards.
disable-model-invocation: true
---

# Show me your work

A decision log, not a tool-call log.

## Setup

1. Pick a slug for the task. The file is `.audit/<task-slug>.tsv` in the repo.
2. Add `.audit/` to `.git/info/exclude` (unless it is there), so the log is not committed. If the user wants it reviewed, they can remove that line.
3. Create the file with the header row: `ts`, `phase`, `decision`, `why`, `evidence`, `result`, separated by tabs.

## During the run

Append one row per real decision: a choice between options, a skipped check, a changed scope, a guess, a reuse-or-write call. Not one per tool call. Use your own file tools to append; there is no script.

- `ts` is an ISO time; `phase` is for example plan, build, verify.
- `evidence` is a file:line, a command or a test name.
- `result` is what happened afterwards; update it with a new row, never edit old rows.
- A cell that starts with `=`, `+`, `-` or `@` gets a leading apostrophe, so spreadsheets do not read it as a formula.
- Tabs and newlines inside a cell become spaces.

## Before handing back

1. Reread the log against what was actually done (`git log`, `git diff --stat`). Add rows for decisions that are missing; correct results that turned out wrong.
2. End the reply with an **Attention** section: the decisions the user should check, such as guesses, skipped checks and scope changes, each with its log row. If there are none, say so.

## Gotchas

- Do not log secrets or tokens.
- The log supports the work; do not let it slow it down.
