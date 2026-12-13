#!/usr/bin/env python3
"""SessionStart hook: injects a short lean-stack router plus the model sheet as context.

Opt-in: on only when LEAN_STACK_ROUTER is 1/on/true (repo context files tend to add
exploration and cost without better results, Gloaguen et al. 2026).  The sheet is $LEAN_STACK_HOME/models.md
(default ~/.lean-stack/models.md) if present, else lean-models.md of the plugin.
Never fails the session.
"""
import json, os, sys
from pathlib import Path

INTRO = ("lean-stack is active. Start non-trivial work with /lean <task>. "
         "Run reuse-scan before any new class, module or helper, lean-gate before push or MR, "
         "commit-slice after each green step. "
         "Subtract before you add; migrate callers, then delete the legacy API, no compatibility layers.")

def sheet():
    home = Path(os.environ.get("LEAN_STACK_HOME") or Path.home() / ".lean-stack")
    for p in (home / "models.md", Path(__file__).resolve().parent.parent / "lean-models.md"):
        if p.is_file():
            return p.read_text(encoding="utf-8").strip()
    return ""

def main():
    try:
        if os.environ.get("LEAN_STACK_ROUTER", "").strip().lower() not in ("1", "on", "true"):
            return
        text = f"{INTRO}\n\n{sheet()}".strip()
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    except Exception:
        pass

if __name__ == "__main__":
    main()
    sys.exit(0)
