# Agentic-Skill-Set

Personal Claude Code marketplace. Plan and rationale: [VORSCHLAG.md](VORSCHLAG.md).

## lean-stack (0.1.0, phase 2)

A thin house layer over ponytail and Matt Pocock's skills.

- **Skill `reuse-scan`**: before new code is written, it searches the house libraries across repos (Java, SARL and Python sources, Maven jars) plus the current repo, and records per building block whether something was reused or why it is new.
- **Skill `lean-gate`**: before push or MR, `scripts/lean_check.py` measures the diff against the branch start (lines per class and budget, copied blocks inside the diff, in the repo and in the libraries, comment ratio, single-use types, config options nobody sets, commit sizes), then the agent fixes or justifies each finding and runs `ponytail-review`.
- **Skill `commit-slice`**: commit small after each green step, in the convention derived from `git log`; data, code, tests and docs in separate commits; never on main, never push.
- **Hook `lean_check --hook`** (Stop): prints the one-line summary as a system message when code changed since the branch start. Never blocks, always exits 0.
- **Hook `git_guard`** (PreToolUse on Bash/PowerShell): blocks force pushes and asks before pushing to `main`/`master` or running `git reset --hard`.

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
