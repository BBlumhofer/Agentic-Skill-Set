"""Stage 0 calibration of lean_check on real history. Read-only: only runs lean_check --head (git objects).

  python tests/calibration_lean_check.py

Cases: the rejected carrier-management delivery, the reworked branch, and ordinary human commits.
Exit 1 if the rejected delivery does not fail hard or more than one control commit fails hard.
"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path

REPOS = Path("~/source/repos/agent_transfer").expanduser()
CHECK = Path(__file__).resolve().parents[1] / "plugins/lean-stack/skills/lean-gate/scripts/lean_check.py"
LIBS = REPOS / "javalibraries"
BASE = "40228ad"
CASES = [("rejected delivery", "mas-wt/deliver", BASE, "44afa97"), ("after rework (cm/v5)", "mas-wt/v5", BASE, "2fe5cad")]
CONTROLS = ["bec6458", "b99b6b9", "769bf90", "dea0d35", "c25720b"]
LARGER = ["4838f6c", "4370a24", "514800a", "f538780", "486433b"]  # bigger human commits, informational only

def run(repo, base, head, env):
    t = time.time()
    r = subprocess.run([sys.executable, str(CHECK), base, "--head", head, "--libs", "--json"], cwd=REPOS / repo,
                       capture_output=True, text=True, env=env)
    return json.loads(r.stdout), time.time() - t

def row(name, r, secs):
    l, c = r["loc"], r["comments"]
    com = "-" if c.get("added") is None else f"{c['added']:.0%}/{(c['repo'] or 0):.0%}"
    return (f"{name:22} {l['prod'][0]:>6} {l['test'][0]:>6} {len(r['dups']):>5} {com:>8} {len(r['single_use']):>6} "
            f"{len(r['unset_options']):>5} {r['commits_hard']:>5} {r['commits_warn']:>4} {r['commits_max']:>6} {r['status']:>5} {secs:>5.1f}s")

def main():
    if not (REPOS / "mas-wt/deliver").exists():
        print("repos not found, skipped")
        return 0
    with tempfile.TemporaryDirectory() as home:
        Path(home, "libraries.txt").write_text(str(LIBS) + "\n", encoding="utf-8")
        env = {**os.environ, "LEAN_STACK_HOME": home}
        print(f"{'case':22} {'prod+':>6} {'test+':>6} {'dups':>5} {'comm a/r':>8} {'1use':>6} {'unset':>5} {'>1000':>5} {'>400':>4} {'max':>6} {'':>5} {'time':>6}")
        results = {}
        for name, repo, base, head in CASES:
            results[name], secs = run(repo, base, head, env)
            print(row(name, results[name], secs))
        controls = []
        for sha in CONTROLS:
            r, secs = run("multi-agent-system", sha + "^", sha, env)
            controls.append(r)
            print(row("control " + sha, r, secs))
            for w in r["hard"]:
                print(f"{'':24}hard: {w}")
        print("larger human commits, informational (not part of the exit code):")
        for sha in LARGER:
            r, secs = run("multi-agent-system", sha + "^", sha, env)
            print(row("larger " + sha, r, secs))
            for w in r["hard"]:
                print(f"{'':24}hard: {w}")
    failed = sum(r["status"] == "FAIL" for r in controls)
    ok = results["rejected delivery"]["status"] == "FAIL" and failed <= 1
    print(f"\ndelivery {results['rejected delivery']['status']}, reworked {results['after rework (cm/v5)']['status']}, "
          f"controls failing hard: {failed}/{len(controls)} -> {'OK' if ok else 'NOT CALIBRATED'}")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
