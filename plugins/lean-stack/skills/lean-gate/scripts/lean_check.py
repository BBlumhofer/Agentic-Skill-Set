#!/usr/bin/env python3
"""Mechanical lean check of a branch diff. No tokens, no network.

  lean_check.py [BASE] [--budget N] [--libs] [--json | --summary] [--hook] [--head REF]

BASE defaults to the branch start: merge-base with the upstream when it is another branch
(e.g. `git branch -u origin/<MR target>`), else with origin/HEAD, main, master, ...
Diff = BASE..HEAD plus the working tree plus untracked files. With --head REF the
check reads only git objects (BASE..REF), never the working tree.
Reports line counts per class, duplicate blocks, comment ratio, single-use types,
config options no config file sets, and oversized commits. Exit 1 on hard failures.
--hook: Stop hook, prints {"systemMessage": ...} when code changed, always exits 0.
"""
import argparse, json, os, re, subprocess, sys
from collections import Counter
from pathlib import Path

WINDOW, MIN_WINDOW_CHARS = 6, 100
BUDGET_HARD_FACTOR = 1.2
COMMIT_WARN, COMMIT_HARD = 400, 1000
COMMENT_FACTOR, COMMENT_MIN = 2.0, 0.12
LIST_CAP, MAX_FILE_BYTES = 15, 1_000_000

C_LIKE = {"java", "sarl", "cs", "ts", "tsx", "js", "jsx", "kt", "go", "c", "cpp", "h", "hpp", "scala"}
HASH_LIKE = {"py", "sh", "rb"}
CODE_EXT = C_LIKE | HASH_LIKE
DOC_EXT = {"md", "rst", "adoc"}
SETTER_EXT = {"json", "yaml", "yml", "properties", "toml", "ini", "xml", "env", "conf", "cfg"}
TEST_DIRS = {"test", "tests", "__tests__"}
TEST_NAME = re.compile(r"^(test_.*|.*_test\..*|.*Tests?\.(java|cs|kt|sarl|scala)|.*\.(spec|test)\.(ts|tsx|js|jsx))$")
SKIP_DIRS = {".git", "target", "build", "dist", "venv", ".venv", "node_modules", "__pycache__", ".idea", "bin", "obj"}
SKIP_LINE = re.compile(r"^[{}()\[\];,]*$|^(import|package|using|#include)\b|^from\s+\S+\s+import\b")
TYPE_RE = r"^\s*(?:(?:public|private|protected|internal|abstract|final|static|sealed|export|default|data|open|partial|declare)\s+)*(class|interface|record|enum%s)\s+(\w+)"
OPTION_RE = re.compile(r'@(?:SerializedName|JsonProperty|JsonAlias)\(\s*(?:value\s*=\s*)?"([^"]+)"|@Value\(\s*"\$\{([\w.\-]+)')

def ext(path):
    name = path.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""

def classify(path):
    parts, e = path.split("/"), ext(path)
    if e in DOC_EXT or "docs" in parts[:-1]:
        return "docs"
    if e not in CODE_EXT or "resources" in parts[:-1]:
        return "data"
    if TEST_DIRS & {p.lower() for p in parts[:-1]} or TEST_NAME.match(parts[-1]):
        return "test"
    return "prod"

def git(top, *args):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=top, capture_output=True)
    return r.returncode, r.stdout.decode("utf-8", "replace")

def comment_flags(lines, e):
    """Per line: 1 comment, 0 code, -1 blank."""
    out, blk = [], False
    for line in lines:
        s = line.strip()
        if not s:
            out.append(-1)
        elif e in HASH_LIKE:
            q = s[:3]
            if blk:
                blk = not ('"""' in s or "'''" in s)
                out.append(1)
            elif q in ('"""', "'''"):
                blk = s.count(q) == 1
                out.append(1)
            else:
                out.append(int(s.startswith("#")))
        elif blk or s.startswith("/*"):
            blk = "*/" not in s
            out.append(1)
        else:
            out.append(int(s.startswith(("//", "*"))))
    return out

_parsed = {}
def parsed(path, text):
    if path not in _parsed:
        lines = text.split("\n")
        if path.startswith("lib:"):
            return lines, comment_flags(lines, ext(path))
        _parsed[path] = (lines, comment_flags(lines, ext(path)))
    return _parsed[path]

# ---------- git access ----------

def resolve_base(top, head):
    h = head or "HEAD"
    tip = git(top, "rev-parse", h)[1].strip()
    cands = ["origin/HEAD", "main", "master", "origin/main", "origin/master"]
    cand = next((c for c in cands if git(top, "rev-parse", "--verify", "-q", c + "^{commit}")[0] == 0), None)
    first = []
    if h == "HEAD":  # a branch that tracks another branch (its MR target) starts there, not at main
        up = git(top, "rev-parse", "--abbrev-ref", "@{upstream}")
        br = git(top, "symbolic-ref", "--short", "-q", "HEAD")[1].strip()
        up = up[1].strip() if up[0] == 0 else ""
        if up and br and up != br and not up.endswith("/" + br):
            first = [up]
    for c in first + ([cand] if cand else []) + (["@{upstream}"] if h == "HEAD" else []):
        rc, mb = git(top, "merge-base", h, c)
        if rc == 0 and mb.strip() and mb.strip() != tip:
            return mb.strip()
    return None

def parse_diff(top, base, head):
    args = ["diff", "-U0", "--no-color", "--no-ext-diff", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/", base] + ([head] if head else [])
    stats, adds, path, old, ln, in_hunk = {}, {}, None, None, 0, False
    for line in git(top, *args)[1].split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
        elif in_hunk and line[:1] == "+":
            stats[path][0] += 1
            if keep_lines(path):
                adds[path].append((ln, line[1:].rstrip("\r")))
            ln += 1
        elif in_hunk and line[:1] == "-":
            stats[path][1] += 1
        elif line.startswith("@@"):
            in_hunk, ln = True, int(re.match(r"@@ -\S+ \+(\d+)", line).group(1))
        elif not in_hunk and line.startswith("--- "):
            old = line[4:].split("\t")[0][2:]
        elif not in_hunk and line.startswith("+++ "):
            new = line[4:].split("\t")[0]
            path = old if new == "/dev/null" else new[2:]
            stats.setdefault(path, [0, 0])
            adds.setdefault(path, [])
    return stats, adds

def keep_lines(path):
    return ext(path) in CODE_EXT or ext(path) in SETTER_EXT

def read_files(top, head, paths):
    """path -> text for text files below MAX_FILE_BYTES; head=None reads the working tree."""
    out = {}
    if head:
        r = subprocess.run(["git", "cat-file", "--batch"], cwd=top, capture_output=True,
                           input="".join(f"{head}:{p}\n" for p in paths).encode())
        buf, pos = r.stdout, 0
        for p in paths:
            nl = buf.index(b"\n", pos)
            hdr, pos = buf[pos:nl].split(), nl + 1
            if len(hdr) == 3 and hdr[1] == b"blob":
                n = int(hdr[2])
                data, pos = buf[pos:pos + n], pos + n + 1
                if n <= MAX_FILE_BYTES and b"\0" not in data[:8000]:
                    out[p] = data.decode("utf-8", "replace")
    else:
        for p in paths:
            try:
                data = Path(top, p).read_bytes()
            except OSError:
                continue
            if len(data) <= MAX_FILE_BYTES and b"\0" not in data[:8000]:
                out[p] = data.decode("utf-8", "replace")
    return out

def library_files(libs_on):
    cfg = Path(os.environ.get("LEAN_STACK_HOME", Path.home() / ".lean-stack")) / "libraries.txt"
    if not libs_on or not cfg.exists():
        return
    for lib in cfg.read_text(encoding="utf-8").splitlines():
        lib = lib.strip()
        if not lib or lib.startswith("#") or not Path(lib).is_dir():
            continue
        for dp, dns, fns in os.walk(lib):
            dns[:] = [d for d in dns if d not in SKIP_DIRS and not d.startswith(".")]
            for f in fns:
                p = Path(dp, f)
                rel = p.relative_to(lib).as_posix()
                if ext(f) in CODE_EXT and classify(rel) == "prod":
                    t = read_files(lib, None, [rel]).get(rel)
                    if t:
                        yield f"lib:{Path(lib).name}/{rel}", t

# ---------- checks ----------

def windows(path, text):
    lines, flags = parsed(path, text)
    nl = [(i, " ".join(l.split())) for i, (l, f) in enumerate(zip(lines, flags), 1) if f == 0]
    nl = [(i, s) for i, s in nl if not SKIP_LINE.match(s)]
    strs = [s for _, s in nl]
    return nl, [(k, hash("\n".join(strs[k:k + WINDOW]))) for k in range(len(strs) - WINDOW + 1)
                if sum(map(len, strs[k:k + WINDOW])) >= MIN_WINDOW_CHARS]

def find_dups(added, files, libs_on):
    """added: prod path -> set of added line numbers. Returns merged blocks."""
    wins, first, desc = {}, {}, {}
    for p, aset in added.items():
        nl, ws = windows(p, files[p])
        wins[p] = (nl, [(k, h) for k, h in ws if all(nl[j][0] in aset for j in range(k, k + WINDOW))])
        for k, h in wins[p][1]:
            if h in first and not (first[h][0] == p and k - first[h][1] < WINDOW):
                fp, fk = first[h]
                desc[(p, k)] = f"added {fp}:{wins[fp][0][fk][0]}"
            first.setdefault(h, (p, k))
    wanted, found = set(first), {}
    def scan(items):
        for p, text, aset in items:
            nl, ws = windows(p, text)
            for k, h in ws:
                if h in wanted and h not in found and not (aset and any(nl[j][0] in aset for j in range(k, k + WINDOW))):
                    found[h] = f"{p}:{nl[k][0]}"
    scan((p, t, added.get(p)) for p, t in files.items() if classify(p) == "prod")
    scan((p, t, None) for p, t in library_files(libs_on))
    blocks = []
    for p, (nl, ws) in wins.items():
        cur = None
        for k, h in ws:
            d = found.get(h) or desc.get((p, k))
            if not d:
                continue
            if cur and k <= cur["end"] + 1:
                cur["end"] = k + WINDOW - 1
            else:
                cur = {"path": p, "k0": k, "end": k + WINDOW - 1, "where": d}
                blocks.append(cur)
    return [{"path": b["path"], "start": wins[b["path"]][0][b["k0"]][0], "end": wins[b["path"]][0][b["end"]][0],
             "lines": b["end"] - b["k0"] + 1, "where": b["where"]} for b in blocks]

def comment_ratio(paths, files, only=None):
    c = k = 0
    for p in paths:
        lines, flags = parsed(p, files[p])
        for i, f in enumerate(flags, 1):
            if f >= 0 and (only is None or i in only[p]):
                c, k = c + f, k + 1
    return c / k if k else None

def single_use_types(added, files):
    cands = []
    for p, aset in added.items():
        rx = re.compile(TYPE_RE % ("|agent|behavior|capacity|skill|event" if ext(p) == "sarl" else ""))
        lines = parsed(p, files[p])[0]
        for i in sorted(aset):
            m = rx.match(lines[i - 1]) if i <= len(lines) else None
            if m:
                cands.append((m.group(2), p, i))
    if not cands:
        return []
    total = Counter()
    for p, t in files.items():
        if classify(p) == "prod":
            total.update(re.findall(r"[A-Za-z_]\w*", t))
    out = []
    for name, p, i in cands:
        own = Counter(re.findall(r"[A-Za-z_]\w*", files[p]))[name]
        ctor = len(re.findall(rf"^\s*(?:(?:public|protected|private|internal)\s+)?{name}\s*\(", files[p], re.M))
        uses = total[name] - own + max(0, own - 1 - ctor)
        if uses <= 1:
            out.append({"name": name, "path": p, "line": i, "uses": uses})
    return out

def unset_options(adds, files, read_setters):
    """Options declared by added annotations (Gson/Jackson/Spring) that no config or data file mentions."""
    opts = {}
    for p, lines in adds.items():
        if classify(p) != "prod":
            continue
        for ln, text in lines:
            for m in OPTION_RE.finditer(text):
                name = m.group(1) or m.group(2)
                norm = re.sub(r"[^a-z0-9]", "", name.lower())
                if len(norm) >= 4:
                    opts.setdefault(norm, {"key": name, "path": p, "line": ln})
    if not opts:
        return []
    blob = "".join(re.sub(r"[^a-z0-9]", "", t.lower()) for t in read_setters().values())
    return [o for n, o in opts.items() if n not in blob]

def commit_sizes(top, base, head):
    out, cur = [], None
    for line in git(top, "log", "--no-merges", "--numstat", "--format=@%h %s", f"{base}..{head or 'HEAD'}")[1].split("\n"):
        if line.startswith("@"):
            sha, _, subject = line[1:].partition(" ")
            cur = {"sha": sha, "subject": subject[:70], "lines": 0}
            out.append(cur)
        elif cur and line.count("\t") == 2:
            a, _, p = line.split("\t")
            if a != "-" and classify(p) in ("prod", "test"):
                cur["lines"] += int(a)
    return out

# ---------- orchestration ----------

def analyze(top, base, head, budget, libs_on):
    _parsed.clear()
    stats, adds = parse_diff(top, base, head)
    if head:
        paths = git(top, "ls-tree", "-r", "--name-only", head)[1].split("\n")
    else:
        paths = git(top, "ls-files")[1].split("\n")
        untracked = [p for p in git(top, "ls-files", "--others", "--exclude-standard")[1].split("\n") if p]
        for p, t in read_files(top, None, untracked).items():
            n = t.count("\n") + (not t.endswith("\n"))
            stats[p] = [n, 0]
            adds[p] = [(i, l.rstrip("\r")) for i, l in enumerate(t.split("\n"), 1)][:n] if keep_lines(p) else []
        paths += untracked
    paths = [p for p in paths if p]
    loc = {c: [0, 0] for c in ("prod", "test", "data", "docs")}
    for p, (a, d) in stats.items():
        loc[classify(p)][0] += a
        loc[classify(p)][1] += d
    res = {"base": base, "head": head or "WORKTREE", "loc": loc, "budget": budget, "dups": [], "comments": {},
           "single_use": [], "unset_options": [], "commits": commit_sizes(top, base, head)}
    code_paths = [p for p in paths if ext(p) in CODE_EXT]
    files = read_files(top, head, code_paths) if loc["prod"][0] or loc["test"][0] else {}
    added = {p: {ln for ln, _ in adds[p]} for p in adds if p in files and classify(p) == "prod" and adds[p]}
    if added:
        res["dups"] = find_dups(added, files, libs_on)
        res["single_use"] = single_use_types(added, files)
        exts = {ext(p) for p in added}
        rest = [p for p in files if classify(p) == "prod" and p not in added and ext(p) in exts]
        res["comments"] = {"added": comment_ratio(list(added), files, added), "repo": comment_ratio(rest, files)}
        setters = [p for p in paths if ext(p) in SETTER_EXT and classify(p) == "data"]
        res["unset_options"] = unset_options({p: adds[p] for p in added}, files, lambda: read_files(top, head, setters))
    hard, warn = [], []
    prod_added = loc["prod"][0]
    if budget:
        if prod_added > budget * BUDGET_HARD_FACTOR:
            hard.append(f"prod +{prod_added} exceeds budget {budget} by more than {round((BUDGET_HARD_FACTOR - 1) * 100)}%")
        elif prod_added > budget:
            warn.append(f"prod +{prod_added} exceeds budget {budget}")
    big = [c for c in res["commits"] if c["lines"] > COMMIT_HARD]
    mid = [c for c in res["commits"] if COMMIT_WARN < c["lines"] <= COMMIT_HARD]
    if big:
        hard.append(f"{len(big)} commit(s) adding over {COMMIT_HARD} prod/test lines")
    if mid:
        warn.append(f"{len(mid)} commit(s) adding over {COMMIT_WARN} prod/test lines")
    if res["dups"]:
        hard.append(f"{len(res['dups'])} duplicate block(s) of added prod code")
    cm = res["comments"]
    if cm.get("added") is not None and cm["added"] > max(COMMENT_MIN, COMMENT_FACTOR * (cm["repo"] or 0)):
        warn.append(f"comment ratio {cm['added']:.0%} vs repo {(cm['repo'] or 0):.0%}")
    if res["single_use"]:
        warn.append(f"{len(res['single_use'])} single-use type(s)")
    if res["unset_options"]:
        warn.append(f"{len(res['unset_options'])} config option(s) no config file sets")
    res.update(hard=hard, warn=warn, status="FAIL" if hard else "WARN" if warn else "OK",
               commits_hard=len(big), commits_warn=len(mid),
               commits_max=max((c["lines"] for c in res["commits"]), default=0))
    return res

def summary(r):
    l, b = r["loc"], r["budget"]
    bud = f" (budget {b} {'OVER' if l['prod'][0] > b else 'ok'})" if b else ""
    cm = r["comments"]
    com = "comments n/a" if cm.get("added") is None else f"comments {cm['added']:.0%} (repo {(cm['repo'] or 0):.0%})"
    mid = f", {r['commits_warn']} >{COMMIT_WARN}" if r["commits_warn"] else ""
    return (f"lean_check: prod +{l['prod'][0]}/-{l['prod'][1]}{bud}, test +{l['test'][0]}, data +{l['data'][0]} | "
            f"{len(r['dups'])} dup blocks, {com}, {len(r['single_use'])} single-use types, "
            f"{len(r['unset_options'])} unset config keys, {r['commits_hard']} commits >{COMMIT_HARD}{mid} | {r['status']}")

def report(r):
    def cap(title, items):
        if items:
            print(f"\n{title}")
            for s in items[:LIST_CAP]:
                print("  " + s)
            if len(items) > LIST_CAP:
                print(f"  +{len(items) - LIST_CAP} more")
    print(summary(r))
    cap("Hard failures:", r["hard"])
    cap("Warnings:", r["warn"])
    cap("Duplicate blocks (added prod code repeated elsewhere):",
        [f"{d['path']}:{d['start']}-{d['end']} ({d['lines']} lines) <- {d['where']}" for d in r["dups"]])
    cap("Single-use types:", [f"{t['name']} {t['path']}:{t['line']} ({t['uses']} uses)" for t in r["single_use"]])
    cap("Config options no config file sets:", [f"{o['key']} {o['path']}:{o['line']}" for o in r["unset_options"]])
    cap("Large commits:", [f"{c['sha']} {c['lines']} lines  {c['subject']}" for c in r["commits"] if c["lines"] > COMMIT_WARN])

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?")
    ap.add_argument("--budget", type=int)
    ap.add_argument("--libs", action="store_true", help="also compare with libraries registered for reuse_index")
    ap.add_argument("--head", help="check BASE..REF from git objects only")
    fmt = ap.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true")
    fmt.add_argument("--summary", action="store_true")
    ap.add_argument("--hook", action="store_true")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if args.hook:
        try:
            sys.stdin.read()
            top = git(os.getcwd(), "rev-parse", "--show-toplevel")[1].strip()
            base = top and resolve_base(top, None)
            if base:
                r = analyze(top, base, None, None, False)
                if any(r["loc"][c] != [0, 0] for c in ("prod", "test")):
                    print(json.dumps({"systemMessage": summary(r)}))
        except Exception:
            pass
        return 0
    top = git(os.getcwd(), "rev-parse", "--show-toplevel")[1].strip()
    if not top:
        print("lean_check: not in a git repository", file=sys.stderr)
        return 2
    base = args.base or resolve_base(top, args.head)
    if not base:
        print("lean_check: no base found (HEAD is the main branch and has no upstream); pass BASE", file=sys.stderr)
        return 2
    r = analyze(top, base, args.head, args.budget, args.libs)
    if args.json:
        print(json.dumps(r, indent=1))
    elif args.summary:
        print(summary(r))
    else:
        report(r)
    return 1 if r["hard"] else 0

if __name__ == "__main__":
    sys.exit(main())
