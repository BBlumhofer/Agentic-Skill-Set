# Agentic-Skill-Set

Personal Claude Code marketplace. Plan and rationale: [VORSCHLAG.md](VORSCHLAG.md).

## lean-stack (0.1.0, phase 1)

A thin house layer over ponytail and Matt Pocock's skills.

- **Skill `reuse-scan`**: before new code is written, it searches the house libraries across repos (Java, SARL and Python sources, Maven jars) plus the current repo, and records per building block whether something was reused or why it is new.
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
```
