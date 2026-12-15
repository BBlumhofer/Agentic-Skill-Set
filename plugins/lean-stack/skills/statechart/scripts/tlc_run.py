#!/usr/bin/env python3
"""Run TLC on a TLA+ spec and write report.md and chart.mmd.

  tlc_run.py SPEC.tla [--config SPEC.cfg] --out DIR [--graph]

Exit 0 ok, 1 property violated, 2 tool or setup error.
"""
import argparse, hashlib, os, re, shutil, subprocess, sys
from pathlib import Path

URL = "https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar"
SHA = "936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88"
MAX_GRAPH = 500
STATE_RE = re.compile(r"^State (\d+): (.*)$")


def parse_output(text):
    """Return dict: result, name, distinct, total, trace [(action, {var: val})]."""
    res = {"result": "ok", "name": "", "distinct": None, "total": None, "trace": []}
    m = re.search(r"Invariant (\S+) is violated", text)
    if m:
        res.update(result="invariant", name=m.group(1))
    elif "Deadlock reached" in text:
        res["result"] = "deadlock"
    elif re.search(r"Temporal properties were violated|Property (\S+) is violated", text):
        res["result"] = "temporal"
    elif re.search(r"Parsing or semantic analysis failed|Fatal errors while parsing|Error:|Semantic error|TLC threw", text):
        res["result"] = "error"
    m = re.search(r"(\d+) states generated, (\d+) distinct states found", text)
    if m:
        res["total"], res["distinct"] = int(m.group(1)), int(m.group(2))
    cur, key = None, None
    for line in text.splitlines():
        s = STATE_RE.match(line)
        if s:
            label = s.group(2)
            action = re.match(r"<(\w+)", label)
            cur = ("Init" if label.startswith("<Initial") else action.group(1) if action else label, {})
            res["trace"].append(cur)
        elif cur is not None and line.startswith("/\\ "):
            k, _, v = line[3:].partition(" = ")
            key = k.strip()
            cur[1][key] = v.strip()
        elif cur is not None and key and line.startswith(" ") and line.strip():
            cur[1][key] += " " + line.strip()
        elif cur is not None and line.strip():
            cur, key = None, None
    return res


def changed_vars(trace):
    prev, rows = {}, []
    for i, (action, vs) in enumerate(trace, 1):
        diff = {k: v for k, v in vs.items() if prev.get(k) != v}
        rows.append((i, action, diff))
        prev = vs
    return rows


def label(text):
    return '"' + text.replace('"', "'").replace("\\n", "<br/>").replace("\n", "<br/>") + '"'


def trace_mermaid(trace, title=""):
    """Flowchart of the bug path; each node shows the variables that changed, the last one is marked."""
    out = ["flowchart TD"]
    rows = changed_vars(trace)
    for i, action, diff in rows:
        out.append(f"    S{i}[{label(chr(10).join(f'{k} = {v}' for k, v in diff.items()) or 'no change')}]")
        if i > 1:
            out.append(f'    S{i-1} -->|"{action}"| S{i}')
    if rows and title:
        out += [f"    S{len(rows)} --- X{{{label(title)}}}", "    style X fill:#f99"]
    return "\n".join(out) + "\n"


def dot_to_mermaid(dot):
    """Convert TLC dot output to a flowchart with state labels, or None when over MAX_GRAPH states."""
    nodes = re.findall(r'^\s*(-?\d+)\s*\[label="((?:[^"\\]|\\.)*)"', dot, re.M)
    if len(nodes) > MAX_GRAPH:
        return None
    ids = {}
    out = ["flowchart TD"]
    for n, lab in nodes:
        ids[n] = f"N{len(ids)}"
        text = lab.replace('\\"', '"').replace("/\\\\ ", "")
        out.append(f"    {ids[n]}[{label(text)}]")
    for m in re.finditer(r'^\s*(-?\d+)\s*->\s*(-?\d+)(?:\s*\[label="(.*?)")?', dot, re.M):
        a, b = (ids.setdefault(x, f"N{len(ids)}") for x in m.group(1, 2))
        out.append(f'    {a} -->|"{m.group(3)}"| {b}' if m.group(3) else f"    {a} --> {b}")
    return "\n".join(out) + "\n"


def report_md(res):
    title = {"ok": "ok, no violation", "invariant": f"invariant {res['name']} violated",
             "deadlock": "deadlock", "temporal": "temporal property violated", "error": "parse or semantic error"}[res["result"]]
    out = [f"# TLC result: {title}", "", f"States: {res['total']} generated, {res['distinct']} distinct", ""]
    if res["trace"]:
        out += ["| Step | Action | Changed |", "|---|---|---|"]
        for i, action, diff in changed_vars(res["trace"]):
            out.append(f"| {i} | {action} | {', '.join(f'{k} = {v}' for k, v in diff.items())} |")
    return "\n".join(out) + "\n"


def find_jar():
    jar = Path(os.environ.get("TLA2TOOLS") or Path.home() / ".lean-stack" / "tla2tools.jar")
    if not jar.is_file():
        print(f"tla2tools.jar not found at {jar}.\nDownload {URL}\nsha256 {SHA}\nsave it to ~/.lean-stack/ or set TLA2TOOLS.", file=sys.stderr)
        return None
    if hashlib.sha256(jar.read_bytes()).hexdigest() != SHA:
        print(f"sha256 mismatch for {jar}; expected {SHA}", file=sys.stderr)
        return None
    return jar


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--config")
    ap.add_argument("--out", required=True)
    ap.add_argument("--graph", action="store_true")
    a = ap.parse_args(argv)
    jar = find_jar()
    java = os.environ.get("JAVA") or shutil.which("java")
    if not jar or not java:
        if not java:
            print("java not found; set JAVA or add it to PATH", file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cmd = [java, "-XX:+UseParallelGC", "-cp", str(jar), "tlc2.TLC", "-workers", "1", "-cleanup", "-metadir", str(out / "states")]
    if a.graph:
        cmd += ["-dump", "dot,actionlabels", str(out / "graph")]
    cmd += ["-config", a.config or str(Path(a.spec).with_suffix(".cfg")), a.spec]
    p = subprocess.run(cmd, capture_output=True, text=True)
    text = p.stdout + p.stderr
    (out / "tlc.out").write_text(text, encoding="utf-8")
    res = parse_output(text)
    if res["result"] == "ok" and p.returncode != 0:
        res["result"] = "error"
    (out / "report.md").write_text(report_md(res), encoding="utf-8")
    if res["trace"]:
        (out / "chart.mmd").write_text(trace_mermaid(res["trace"], report_md(res).splitlines()[0][len("# TLC result: "):]), encoding="utf-8")
    elif a.graph and res["result"] == "ok" and (out / "graph.dot").is_file():
        chart = dot_to_mermaid((out / "graph.dot").read_text(encoding="utf-8"))
        (out / "chart.mmd").write_text(chart or f"%% too big: more than {MAX_GRAPH} states\n", encoding="utf-8")
    print((out / "report.md").read_text(encoding="utf-8"))
    return {"ok": 0, "error": 2}.get(res["result"], 1)


if __name__ == "__main__":
    sys.exit(main())
