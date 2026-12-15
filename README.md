# Agentic-Skill-Set

Personal Claude Code marketplace. How to work with it: [ANLEITUNG.md](ANLEITUNG.md). Which skill to use at which step, on four pages: [cheat sheet (PDF)](docs/lean-stack-cheatsheet.pdf). Plan and rationale: [VORSCHLAG.md](VORSCHLAG.md).

## lean-stack (0.6.0)

All personal skills in one plugin, so each one is listed as `lean-stack:<name>` and is easy to tell apart from Claude Code's built-in skills. It bundles ponytail, humanizer and Matt Pocock's skills unchanged (see [THIRD_PARTY.md](plugins/lean-stack/THIRD_PARTY.md)); Pocock's `code-review` is named `spec-review`. On top sits a thin house layer:

- **Skill `reuse-scan`**: before new code is written, it searches the house libraries across repos (Java, SARL and Python sources, Maven jars) plus the current repo, and records per building block whether something was reused or why it is new.
- **Skill `lean-gate`**: before push or MR, `scripts/lean_check.py` measures the diff against the branch start (lines per class and budget, copied blocks inside the diff, in the repo and in the libraries, comment ratio, single-use types, config options nobody sets, commit sizes), then the agent fixes or justifies each finding and runs `ponytail-review`. It also holds the commit-as-you-go rules (separate data, code with tests, docs; under about 200 added lines).
- **Skill `scope-cut`** (manual, `/lean-stack:scope-cut`): after grilling or a spec draft, measures comparable code, tabulates blocks (reuse, estimated prod lines, needed for first use), cuts the rest into an Out-of-scope list and writes `Budget: N prod lines` into the spec; `lean-gate` reads that line.
- **Skill `why`** (automatic): answers "warum ist das so?" from git history and GitLab MR discussions, with citations.
- **Manual skills adapted from pstack** (see [THIRD_PARTY.md](plugins/lean-stack/THIRD_PARTY.md)):
  - verification: `statechart` (TLA+ spec, TLC run, Mermaid chart; `scripts/tlc_run.py`), `model-check` (keeps a model-checked promise in sync with the code), `create-verification` (generates a repo-local end-to-end `verify` skill), `blast-radius` (what a change breaks outside its diff, incl. other repos via the reuse index);
  - multi-run, each asks for your yes with a cost estimate first: `interrogate` (adversarial review, findings must be proven by a run), `arena` (several candidates, judge, graft), `swarm` (parallel workers, one report);
  - GitLab and git: `babysit-mr` (drives an MR to green, asks before every push, never merges), `make-mr-easy-to-review`, `fix-merge-conflicts`;
  - process: `correct` (turns repeated corrections into checks), `show-me-your-work` (decision log for long runs).
- **Agents `lean-scout`** (haiku, read-only search) **and `lean-builder`** (sonnet, implements one specified step, commits small, never pushes): the model per role is fixed in their frontmatter, not in instructions.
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

The plugin is read in place from `plugins/lean-stack`, so after pulling or editing, run `/reload-plugins` or start a new session.

`statechart` needs Java and `tla2tools.jar` in `~/.lean-stack/` (or set `TLA2TOOLS`); `tlc_run.py` checks its sha256.

### Cheat sheet

The source is `docs/cheatsheet.html`. After changing it, rebuild the PDF with Edge from the repo root (PowerShell):

```
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --headless=new --disable-gpu --user-data-dir="$env:TEMP\edge-pdf" --no-pdf-header-footer --print-to-pdf="$PWD\docs\lean-stack-cheatsheet.pdf" "file:///$($PWD -replace '\\','/')/docs/cheatsheet.html"
```

Check afterwards that it still has four pages.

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
