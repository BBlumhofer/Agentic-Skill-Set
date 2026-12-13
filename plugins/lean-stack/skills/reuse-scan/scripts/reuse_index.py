#!/usr/bin/env python3
"""Index of house libraries for reuse lookups.

  reuse_index.py add PATH...        register library dirs or jars, then index them
  reuse_index.py build              re-index every registered library
  reuse_index.py list               registered libraries and index age
  reuse_index.py query TERMS [-k N] [--repo DIR]
                                    best matches from all libraries plus DIR
                                    (default: current git repo, indexed live)

Indexes public Python, Java and SARL symbols from source, and class and method
names from jars (via javap if on PATH). A directory full of jars, such as
~/.m2/repository/sf/kl, keeps only the newest version of each artifact.
State lives in $LEAN_STACK_HOME (default ~/.lean-stack): libraries.txt, index/.
"""
import argparse, ast, json, math, os, re, shutil, subprocess, sys, time, zipfile
from collections import Counter
from pathlib import Path

HOME = Path(os.environ.get("LEAN_STACK_HOME", Path.home() / ".lean-stack"))
CONFIG, INDEX = HOME / "libraries.txt", HOME / "index"
SKIP_DIRS = {".git", "target", "build", "dist", "venv", ".venv", "node_modules", "__pycache__", "site-packages", ".idea", "bin", "obj"}
TEST_PATH = re.compile(r"(^|[/\\])(tests?|src[/\\]test)([/\\]|$)|(^|[/\\])test_[^/\\]*\.py$|Tests?\.java$")

# ---------- extraction ----------

def doc_line(text):
    text = re.sub(r"^\s*(/\*\*|\*/?|//)\s?", "", text or "", flags=re.M).strip()
    return re.split(r"(?<=\.)\s|\n", text, maxsplit=1)[0][:120] if text else ""

def py_symbols(src):
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return
    def sig(fn):
        try:
            return f"{fn.name}({ast.unparse(fn.args)})"
        except Exception:
            return f"{fn.name}(...)"
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            yield "function", node.name, "", sig(node), doc_line(ast.get_docstring(node)), node.lineno
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            yield "class", node.name, "", node.name, doc_line(ast.get_docstring(node)), node.lineno
            for m in node.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and (not m.name.startswith("_") or m.name == "__init__"):
                    yield "method", m.name, node.name, sig(m), doc_line(ast.get_docstring(m)), m.lineno

JAVA_TYPE = re.compile(r"^\s*(?!private)(?:(?:public|protected|abstract|final|static|sealed|non-sealed)\s+)*(class|interface|enum|record|@interface)\s+(\w+)")
JAVA_METHOD = re.compile(r"^\s*(?:public|protected)\s+(?:(?:static|final|abstract|synchronized|default|native)\s+|<[^>]*>\s+)*([\w<>\[\],.?\s]+?)\s+(\w+)\s*\(([^)]*)")
SARL_TYPE = re.compile(r"^\s*(?!private)(?:(?:public|protected|abstract|final|static)\s+)*(class|interface|enum|agent|behavior|skill|capacity|event|annotation)\s+(\w+)")
SARL_METHOD = re.compile(r"^\s*(?!private)(?:(?:public|protected|static|abstract|final|synchronized|dispatch)\s+)*def\s+(\w+)\s*(?:\(([^)]*)\))?")

def jvm_symbols(src, sarl=False):
    owner, javadoc, pending = "", "", ""
    for no, line in enumerate(src.splitlines(), 1):
        s = line.strip()
        if s.startswith("/**"):
            pending, javadoc = s, ""
            if "*/" in s:
                javadoc, pending = pending, ""
            continue
        if pending:
            pending += "\n" + s
            if "*/" in s:
                javadoc, pending = pending, ""
            continue
        t = (SARL_TYPE if sarl else JAVA_TYPE).match(line)
        if t:
            owner = t.group(2)
            yield t.group(1), owner, "", owner, doc_line(javadoc), no
            javadoc = ""
            continue
        if sarl:
            m = SARL_METHOD.match(line)
            if m:
                yield "method", m.group(1), owner, f"{m.group(1)}({(m.group(2) or '').strip()})", doc_line(javadoc), no
                javadoc = ""
        else:
            m = JAVA_METHOD.match(line)
            if m and m.group(2) not in {"if", "for", "while", "switch", "return", "new"}:
                yield "method", m.group(2), owner, f"{m.group(2)}({' '.join(m.group(3).split())}): {m.group(1).strip()}", doc_line(javadoc), no
                javadoc = ""
        if s and not s.startswith("@"):
            javadoc = ""

def jar_symbols(jar):
    with zipfile.ZipFile(jar) as z:
        classes = [n[:-6].replace("/", ".") for n in z.namelist()
                   if n.endswith(".class") and "$" not in n and not n.endswith(("module-info.class", "package-info.class"))]
    javap = shutil.which("javap")
    if not javap:
        for c in classes:
            yield "class", c.rsplit(".", 1)[-1], "", c, "", 0
        return
    for i in range(0, len(classes), 150):
        out = subprocess.run([javap, "-public", "-classpath", str(jar), *classes[i:i + 150]],
                             capture_output=True, text=True, errors="ignore").stdout
        owner = ""
        for line in out.splitlines():
            t = re.match(r"^public .*?(class|interface|enum|record) ([\w.]+)", line)
            if t:
                owner = t.group(2).rsplit(".", 1)[-1]
                yield t.group(1), owner, "", t.group(2), "", 0
                continue
            m = re.match(r"^\s+public .*?([\w$]+)\(([^)]*)\)", line)
            if m and owner:
                raw = m.group(2)
                while re.search(r"<[^<>]*>", raw):
                    raw = re.sub(r"<[^<>]*>", "", raw)
                params = ", ".join(p.replace("...", "").rsplit(".", 1)[-1] + ("..." if p.endswith("...") else "")
                                   for p in raw.split(", ") if p)
                yield "method", m.group(1), owner, f"{m.group(1)}({params})", "", 0

def index_tree(root):
    root = Path(root).expanduser().resolve()
    if root.suffix == ".jar":
        return [dict(path=root.name, line=0, kind=k, name=n, owner=o, sig=s, doc=d)
                for k, n, o, s, d, _ in jar_symbols(root)]
    entries, jars = [], {}
    for dirpath, dirnames, files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for f in files:
            p = Path(dirpath, f)
            rel = p.relative_to(root).as_posix()
            if p.suffix == ".jar" and not f.endswith(("-sources.jar", "-javadoc.jar", "-tests.jar")):
                artifact = p.parent.parent  # .../artifact/version/artifact-version.jar
                if artifact not in jars or p.stat().st_mtime > jars[artifact].stat().st_mtime:
                    jars[artifact] = p
                continue
            if p.suffix not in {".py", ".java", ".sarl"} or TEST_PATH.search(rel):
                continue
            src = p.read_text(encoding="utf-8", errors="ignore")
            syms = py_symbols(src) if p.suffix == ".py" else jvm_symbols(src, sarl=p.suffix == ".sarl")
            entries += [dict(path=rel, line=no, kind=k, name=n, owner=o, sig=s, doc=d) for k, n, o, s, d, no in syms]
    for jar in jars.values():
        entries += [dict(path=jar.relative_to(root).as_posix(), lib=jar.parent.parent.name, line=0, kind=k, name=n, owner=o, sig=s, doc=d)
                    for k, n, o, s, d, _ in jar_symbols(jar)]
    return entries

# ---------- storage ----------

def libraries():
    if not CONFIG.exists():
        return []
    return [l.strip() for l in CONFIG.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]

def index_file(lib):
    p = Path(lib).expanduser()
    safe = re.sub(r"[^\w.-]+", "_", str(p.resolve()))[-120:]
    return INDEX / f"{safe}.json"

def build(libs):
    INDEX.mkdir(parents=True, exist_ok=True)
    for lib in libs:
        if not Path(lib).expanduser().exists():
            print(f"missing, skipped: {lib}", file=sys.stderr)
            continue
        t = time.time()
        entries = index_tree(lib)
        index_file(lib).write_text(json.dumps({"lib": lib, "built": time.strftime("%Y-%m-%d %H:%M"), "entries": entries}), encoding="utf-8")
        print(f"{len(entries):6d} symbols  {time.time() - t:5.1f}s  {lib}")

# ---------- ranking ----------

def tokens(text):
    words = re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", text or "")
    return [w.lower().rstrip("s") if len(w) > 3 else w.lower() for w in words]

def doc_terms(e):
    return (tokens(e["name"]) * 3 + tokens(e["owner"]) * 2 + tokens(e["sig"])
            + tokens(e["doc"]) + tokens(e["path"].rsplit(".", 1)[0]))

def rank(entries, query, k):
    q = set(tokens(query))
    docs = [Counter(doc_terms(e)) for e in entries]
    n = len(docs) or 1
    avg = sum(sum(d.values()) for d in docs) / n
    df = Counter(t for d in docs for t in q if t in d)
    scored = []
    for e, d in zip(entries, docs):
        length, s = sum(d.values()), 0.0
        for t in q:
            if t in d:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * length / avg))
        if s:
            scored.append((s + 0.5 * len(q & set(tokens(e["name"]))), e))  # bonus: term in the name itself
    scored.sort(key=lambda x: -x[0])
    seen, best = set(), []
    for s, e in scored:  # one hit per symbol: source and jar copies, overloads
        key = (e["kind"], e["owner"], e["name"])
        if key not in seen:
            seen.add(key)
            best.append((s, e))
    return best[:k]

def git_root(path):
    r = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None

def query(terms, k, repo):
    entries, ages = [], []
    for lib in libraries():
        f = index_file(lib)
        if f.exists():
            data = json.loads(f.read_text(encoding="utf-8"))
            name = Path(lib).name
            entries += [dict(e, lib=e.get("lib") or name) for e in data["entries"]]
            ages.append(data["built"])
    if repo and str(Path(repo).resolve()) not in {str(Path(l).expanduser().resolve()) for l in libraries()}:
        entries += [dict(e, lib="(this repo)") for e in index_tree(repo)]
    if not entries:
        print("Index is empty. Register libraries first: reuse_index.py add <dir-or-jar>...", file=sys.stderr)
        return 1
    print(f"# {len(entries)} symbols, {len(libraries())} libraries (oldest index {min(ages) if ages else '-'})"
          + (f", plus live repo {repo}" if repo else ""))
    for s, e in rank(entries, terms, k):
        owner = f"{e['owner']}." if e["owner"] and e["kind"] == "method" else ""
        where = f"{e['path']}:{e['line']}" if e["line"] else e["path"]
        doc = f"  -- {e['doc']}" if e["doc"] else ""
        print(f"{s:5.1f}  {e['lib']}  {where}  {e['kind']} {owner}{e['sig']}{doc}")
    return 0

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("paths", nargs="+")
    sub.add_parser("build"); sub.add_parser("list")
    q = sub.add_parser("query"); q.add_argument("terms", nargs="+"); q.add_argument("-k", type=int, default=10)
    q.add_argument("--repo", help="repo to index live (default: current git repo; 'none' to skip)")
    args = ap.parse_args(argv)
    if args.cmd == "add":
        HOME.mkdir(parents=True, exist_ok=True)
        known = libraries()
        new = [str(Path(p).expanduser().resolve()) for p in args.paths]
        missing = [p for p in new if not Path(p).exists()]
        if missing:
            print("not found: " + ", ".join(missing), file=sys.stderr)
            return 2
        new = [p for p in new if p not in known]
        with CONFIG.open("a", encoding="utf-8") as f:
            f.writelines(p + "\n" for p in new)
        build(new)
    elif args.cmd == "build":
        build(libraries())
    elif args.cmd == "list":
        for lib in libraries():
            f = index_file(lib)
            built = json.loads(f.read_text(encoding="utf-8"))["built"] if f.exists() else "not indexed"
            print(f"{built:16}  {lib}")
    else:
        repo = None if args.repo == "none" else (args.repo or git_root(Path.cwd()))
        return query(" ".join(args.terms), args.k, repo)
    return 0

if __name__ == "__main__":
    sys.exit(main())
