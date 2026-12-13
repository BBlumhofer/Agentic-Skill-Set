#!/usr/bin/env python3
"""PreToolUse guard for Bash/PowerShell git commands.

deny: force pushes (-f, --force, --force-with-lease, --mirror, +refspec)
ask:  pushes to main/master (explicit, --all, or implicitly from that branch), git reset --hard
deny: pushes whose branch fails lean_check hard (off with LEAN_STACK_PUSH_GATE=0 in Claude Code's environment;
      an env assignment inside the command does not reach this hook)
Anything it cannot parse is allowed; Claude Code's own permission rules still apply.
"""
import importlib.util, json, os, re, shlex, subprocess, sys
from pathlib import Path

PROTECTED = {"main", "master"}

def git_args(segment):
    try:
        toks = shlex.split(segment, posix=True)
    except ValueError:
        toks = segment.split()
    for i, t in enumerate(toks):
        if re.fullmatch(r"\w+=.*|&", t):  # env assignment, PowerShell call operator
            continue
        if re.search(r"(^|[/\\])git(\.exe)?$", t):
            args, cwd, j = toks[i + 1:], None, 0
            while j < len(args) and args[j].startswith("-"):  # git -C dir / -c k=v before the subcommand
                if args[j] in ("-C", "-c") and j + 1 < len(args):
                    cwd = args[j + 1] if args[j] == "-C" else cwd
                    j += 2
                else:
                    j += 1
            return args[j:], cwd
        break  # first word is another program: `echo git push` is not a push
    return None, None

def current_branch(cwd):
    try:
        r = subprocess.run(["git", "-C", cwd or ".", "symbolic-ref", "--short", "HEAD"],
                           capture_output=True, text=True, timeout=3)
        return r.stdout.strip()
    except Exception:
        return ""

def lean_gate(cwd):
    """Hard lean_check failures of the committed branch, or None. Fails open."""
    if os.environ.get("LEAN_STACK_PUSH_GATE", "").strip().lower() in ("0", "off", "false"):
        return None
    try:
        spec = importlib.util.spec_from_file_location(
            "lean_check", Path(__file__).resolve().parent.parent / "skills/lean-gate/scripts/lean_check.py")
        lc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lc)
        top = lc.git(cwd or os.getcwd(), "rev-parse", "--show-toplevel")[1].strip()
        base = top and lc.resolve_base(top, "HEAD")
        if not base:
            return None
        r = lc.analyze(top, base, "HEAD", None, False)
        if r["hard"]:
            return (f"{'; '.join(r['hard'])}. Fix them with the lean-gate skill, or explain to the user why they stay "
                    f"and let the user push. {lc.summary(r)}")
    except Exception:
        return None
    return None

def check(command, cwd):
    for segment in re.split(r"&&|\|\||[;|\n]", command):
        args, git_cwd = git_args(segment)
        if not args:
            continue
        sub, rest = args[0], args[1:]
        if sub == "reset" and "--hard" in rest:
            return "ask", "git reset --hard discards uncommitted work."
        if sub != "push":
            continue
        opts = [a for a in rest if a.startswith("-")]
        pos = [a for a in rest if not a.startswith("-")]
        if any(o in ("--force", "--mirror") or o.startswith("--force-with-lease") or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", o)
               for o in opts) or any(p.startswith("+") for p in pos[1:]):
            return "deny", "Force-push is blocked. Push under a new branch name instead and tell the user which branch is outdated."
        if "--all" in opts:
            return "ask", "git push --all also pushes main/master."
        if "--delete" in opts or "-d" in opts:
            continue
        repo = os.path.join(cwd or ".", git_cwd) if git_cwd else cwd
        gate = lean_gate(repo)
        if gate:
            return "deny", gate
        refspecs = pos[1:]
        targets = [r.split(":")[-1].removeprefix("refs/heads/") for r in refspecs] or ["HEAD"]
        targets = [current_branch(git_cwd or cwd) if t == "HEAD" else t for t in targets]
        hit = [t for t in targets if t in PROTECTED]
        if hit:
            return "ask", f"Push to {hit[0]}: protected branch, needs the user's explicit go."
    return None, None

def main():
    try:
        data = json.load(sys.stdin)
        command = data.get("tool_input", {}).get("command", "")
    except Exception:
        return 0
    decision, reason = check(command, data.get("cwd"))
    if decision:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": decision,
                                                 "permissionDecisionReason": f"lean-stack git guard: {reason}"}}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
