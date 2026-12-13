#!/usr/bin/env python3
"""Stage-2 benchmark: replay real small commits as agent tasks, with and without lean-stack.

  stage2.py [--arms with,without] [--runs N] [--task ID] [--budget USD] [--keep] [--dry-run]

--dry-run applies the real commit instead of calling claude, to validate the scorer.
Scoring is by script only: hidden tests, own tests, lines vs the real commit, reuse
recall against the reuse index, dup blocks and commit sizes from lean_check.
"""
import argparse, builtins, json, keyword, os, re, shutil, stat, subprocess, sys, tempfile, time
from pathlib import Path

BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parent
LEAN = ROOT / "plugins/lean-stack/skills/lean-gate/scripts/lean_check.py"
HOME = Path(os.environ.get("LEAN_STACK_HOME", Path.home() / ".lean-stack"))
TEST_PATH = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$")
TEST_FILE = re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.py$")
WINGET = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages/Anthropic.ClaudeCode_Microsoft.Winget.Source_8wekyb3d8bbwe/claude.exe"
COMMON = set(dir(builtins)) | set(keyword.kwlist)
SPECIFIC = re.compile(r"^(?!__)(?=.{6,})(?:[A-Za-z]+_\w+|[A-Z]?[a-z]+[A-Z]\w*)$")  # snake_with_underscore or CamelCase: drops generic words like name, init

def run(cmd, cwd=None, timeout=None, env=None):
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)  # whole tree, not just the launcher
        p.communicate()
        raise
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)

def git(cwd, *args):
    return run(["git", "-C", str(cwd), *args]).stdout

def norm(p):
    return os.path.normcase(str(Path(p).resolve()))

def venv_python(src):
    for cand in (src / "venv/Scripts/python.exe", src.parent / "pyuaadapter-ca-modul/venv/Scripts/python.exe"):
        if cand.exists():
            return str(cand), cand.parent.parent.parent != src
    return sys.executable, True

def added_prod_lines(text):
    """Added lines of non-test .py files from a `git diff -U0` / `git show` text."""
    keep, out = False, []
    for line in text.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
            keep = path.endswith(".py") and not TEST_PATH.search(path)
        elif line.startswith("+") and keep:
            out.append(line[1:])
    return out

def idents(lines):
    return set(re.findall(r"[A-Za-z_]\w+", "\n".join(lines)))

def library_names(src):
    names = set()
    for f in (HOME / "index").glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        if norm(data["lib"]) == norm(src):
            continue
        names |= {e["name"] for e in data["entries"] if SPECIFIC.match(e["name"]) and e["name"] not in COMMON}
    return names

def lean(clone, base, *extra):
    r = run([sys.executable, str(LEAN), base, "--json", *extra], cwd=clone)
    return json.loads(r.stdout)

def run_pytest(py, clone, files, timeout):
    if not files:
        return dict(status="none", summary="no test files", files=0)
    try:
        r = run([py, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts=", *files], cwd=clone, timeout=timeout)
    except subprocess.TimeoutExpired:
        return dict(status="timeout", summary=f"timeout after {timeout}s", files=len(files))
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    err = next((l for l in lines if re.match(r"E\s|.*(Error|ImportError)", l)), "")
    return dict(status="pass" if r.returncode == 0 else "fail", summary=lines[-1] if lines else r.stderr.strip()[-200:],
                first_error=err.strip()[:200], files=len(files))

def claude_cmd(prompt, arm, budget):
    exe = shutil.which("claude") or str(WINGET)
    cmd = [exe, "-p", prompt, "--model", "sonnet", "--max-turns", "40", "--max-budget-usd", str(budget),
           "--output-format", "json", "--permission-mode", "acceptEdits",
           "--allowedTools", "Bash Read Edit Write Glob Grep Skill Agent"]
    if arm == "without":
        cmd += ["--settings", '{"enabledPlugins":{"lean-stack@agentic-skill-set":false}}']
    return cmd

def changed_tests(clone, a, b=None):
    names = git(clone, "diff", "--name-only", "--diff-filter=AM", a, *([b] if b else [])).split()
    return [n for n in names if TEST_FILE.search(n)]

def one_run(task, arm, n, args, tmp, outdir):
    src = args.repos / task["repo"]
    clone = tmp / f"{task['id']}-{arm}-{n}"
    sha = task["sha"]
    # same as `git clone` of a local repo, but copies .git directly: no upload-pack/sh spawn, source untouched
    shutil.copytree(src / ".git", clone / ".git", ignore=shutil.ignore_patterns("hooks", "*.lock"))
    parent = git(clone, "rev-parse", f"{sha}^").strip()
    run(["git", "-C", str(clone), "checkout", "-q", "-f", parent])
    py, fallback = venv_python(src)
    row = dict(task=task["id"], arm=arm, run=n, python=py, venv_fallback=fallback)
    if args.dry_run:
        r = run(["git", "-C", str(clone), "cherry-pick", "--no-commit", sha])
        row["claude"] = dict(subtype="dry-run", note=r.stderr.strip()[:200])
    else:
        try:
            # venv first on PATH so the agent can run the tests with plain `python -m pytest`
            env = {**os.environ, "PATH": str(Path(py).parent) + os.pathsep + os.environ["PATH"]}
            r = run(claude_cmd(task["prompt"], arm, args.budget), cwd=clone, timeout=1800, env=env)
            (outdir / f"{task['id']}-{arm}-{n}.json").write_text(r.stdout, encoding="utf-8")
            try:
                row["claude"] = json.loads(r.stdout)
            except ValueError:
                row["claude"] = dict(subtype="bad-json", stderr=r.stderr[-300:])
        except subprocess.TimeoutExpired:
            row["claude"] = dict(subtype="timeout")
    run(["git", "-C", str(clone), "add", "-A"])
    mine = lean(clone, parent, "--libs")
    real = lean(clone, parent, "--head", sha)
    row["lean"] = dict(prod=mine["loc"]["prod"][0], test=mine["loc"]["test"][0], dups=len(mine["dups"]), commits_max=mine["commits_max"])
    row["real_prod"] = real["loc"]["prod"][0]
    row["ratio"] = round(row["lean"]["prod"] / row["real_prod"], 2) if row["real_prod"] else None
    wanted = idents(added_prod_lines(git(clone, "show", "--format=", "-U0", sha))) & library_names(src)
    used = idents(added_prod_lines(git(clone, "diff", "--cached", "-U0", parent)))
    row["recall"] = dict(hit=len(wanted & used), of=len(wanted), missed=sorted(wanted - used)[:30])
    row["own_tests"] = run_pytest(py, clone, changed_tests(clone, "--cached", parent), args.test_timeout)
    hidden = changed_tests(clone, parent, sha)
    if hidden:
        run(["git", "-C", str(clone), "checkout", sha, "--", *hidden])
    row["hidden_tests"] = run_pytest(py, clone, hidden, args.test_timeout)
    return row, clone

def fmt(row):
    c, h, o = row["claude"], row["hidden_tests"]["status"], row["own_tests"]["status"]
    rc = row["recall"]
    usage = c.get("usage") or {}
    return [row["task"], row["arm"], str(row["run"]), f"{h}/{o}", f"{row['lean']['prod']} ({row['real_prod']})",
            str(row["ratio"]), f"{rc['hit']}/{rc['of']}" if rc["of"] else "n/a", str(row["lean"]["dups"]),
            str(row["lean"]["commits_max"]), f"{c['total_cost_usd']:.2f}" if "total_cost_usd" in c else "-",
            str(c.get("num_turns", "-")), c.get("subtype", "-")]

def rmtree(path):
    shutil.rmtree(path, onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arms", default="with,without")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--task")
    ap.add_argument("--budget", type=float, default=1.5)
    ap.add_argument("--repos", type=Path, default=ROOT.parent, help="directory holding the benchmark source repos")
    ap.add_argument("--test-timeout", type=int, default=600, help="seconds per pytest call")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    tasks = [t for t in json.loads((BENCH / "tasks.json").read_text(encoding="utf-8")) if not args.task or t["id"] == args.task]
    outdir = BENCH / "results" / time.strftime("%Y%m%d-%H%M%S")
    outdir.mkdir(parents=True)
    tmp = Path(tempfile.mkdtemp(prefix="stage2-")).resolve()  # long path: Claude Code refuses edits under 8.3 names like BENJAM~1
    rows = []
    head = ["task", "arm", "run", "tests h/own", "prod+ (real)", "ratio", "recall", "dups", "commits_max", "usd", "turns", "result"]
    try:
        for t in tasks:
            for arm in args.arms.split(","):
                for n in range(1, args.runs + 1):
                    row, _ = one_run(t, arm, n, args, tmp, outdir)
                    rows.append(row)
                    (outdir / "results.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
                    print(" | ".join(fmt(row)), flush=True)
    finally:
        if not args.keep:
            rmtree(tmp)
        else:
            print(f"clones kept in {tmp}")
    table = [head] + [fmt(r) for r in rows]
    width = [max(len(r[i]) for r in table) for i in range(len(head))]
    print()
    for r in table:
        print("  ".join(c.ljust(w) for c, w in zip(r, width)))
    print(f"\nresults: {outdir / 'results.json'}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
