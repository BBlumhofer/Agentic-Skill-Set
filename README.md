# Agentic-Skill-Set

Personal Claude Code marketplace. Plan and rationale: [VORSCHLAG.md](VORSCHLAG.md).

## lean-stack (0.1.0, phase 3)

A thin house layer over ponytail and Matt Pocock's skills.

- **Skill `reuse-scan`**: before new code is written, it searches the house libraries across repos (Java, SARL and Python sources, Maven jars) plus the current repo, and records per building block whether something was reused or why it is new.
- **Skill `lean-gate`**: before push or MR, `scripts/lean_check.py` measures the diff against the branch start (lines per class and budget, copied blocks inside the diff, in the repo and in the libraries, comment ratio, single-use types, config options nobody sets, commit sizes), then the agent fixes or justifies each finding and runs `ponytail-review`.
- **Skill `commit-slice`**: commit small after each green step, in the convention derived from `git log`; data, code, tests and docs in separate commits; never on main, never push.
- **Skill `scope-cut`**: after grilling or a spec draft, measures comparable code, tabulates blocks (reuse, estimated prod lines, needed for first use), cuts the rest into an Out-of-scope list and writes `Budget: N prod lines` into the spec; `lean-gate` reads that line.
- **Skill `lean`** (`/lean <task>`): sizes the task S/M/L and routes to the skills above and, if installed, ponytail and Matt Pocock's skills (grilling, to-tickets, wayfinder, implement, tdd, handoff).
- **Agents `lean-scout`** (haiku, read-only search) **and `lean-builder`** (sonnet, implements one specified step, commits small, never pushes). Planning, scope-cut and review stay in the main session.
- **Model sheet `lean-models.md`**: role to model table. A file at `$LEAN_STACK_HOME/models.md` (default `~/.lean-stack/models.md`) replaces it.
- **Hook `session_router`** (SessionStart): injects about 80 words of routing hints plus the model sheet. Off by default; turn it on with `LEAN_STACK_ROUTER=1` in Claude Code's environment (the AGENTS.md study, Gloaguen et al. 2026, found such context adds exploration and >20% cost without better results).
- **Hook `lean_check --hook`** (Stop): prints the one-line summary as a system message when code changed since the branch start. Never blocks, always exits 0.
- **Hook `git_guard`** (PreToolUse on Bash/PowerShell): blocks force pushes and asks before pushing to `main`/`master` or running `git reset --hard`. It also blocks a push when `lean_check` finds hard failures in the committed branch (duplicate blocks, a commit adding over 1,000 lines). Only the agent's pushes go through it; turn it off with `LEAN_STACK_PUSH_GATE=0` in Claude Code's environment.

### Install

```
/plugin marketplace add C:\Users\BenjaminBlumhofer\source\repos\Agentic-Skill-Set
/plugin install lean-stack@agentic-skill-set
```

Register libraries once (the index is shared across repos and lives in `~/.lean-stack`):

```
python plugins/lean-stack/skills/reuse-scan/scripts/reuse_index.py add <library repo or jar folder>...
```

### Tests

```
python -m unittest discover tests        # fixtures, no network
python tests/calibration_stage0.py       # stage 0: review cases against the local libraries
python tests/calibration_lean_check.py   # stage 0: lean_check on the rejected delivery, the rework and human commits (read-only)
```

Run the check by hand: `python plugins/lean-stack/skills/lean-gate/scripts/lean_check.py [BASE] [--budget N] [--libs] [--json | --summary]`. Exit 1 on hard failures.

Measure sessions: `python plugins/lean-stack/scripts/session_stats.py [--project SUBSTR] [--since YYYY-MM-DD] [--last N] [--json]` prints per session prompts, turns, tokens, subagents by model, skills, compactions and lines written, from `~/.claude/projects` (`--root` to override).

### Benchmark

Stage 2 replays real small commits (`bench/tasks.json`) as agent tasks with and without the plugin and scores by script (hidden tests, prod lines vs the real commit, reuse recall, dups, cost). Needs the benchmark repos next to this one and a reuse index (`reuse_index.py add ...`).

```
python bench/stage2.py --dry-run --arms with     # applies the real commit instead of the agent: validates the scorer, no tokens
python bench/stage2.py --task ca-enum-store --arms with,without --runs 1    # real run
```

A real run needs `claude auth login` first. Options: `--budget USD` per run (default 1.5), `--test-timeout SEC` (default 600), `--keep` keeps the clones. Cost cap: 4 tasks x 2 arms x 1 run x 1.5 USD <= 12 USD worst case, typically far less. Results land in `bench/results/<timestamp>/results.json` (git-ignored).
