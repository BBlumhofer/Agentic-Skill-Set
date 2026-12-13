#!/usr/bin/env python3
"""Per-session token and activity stats from Claude Code transcripts (local, read-only)."""
import argparse, collections, json, sys
from pathlib import Path

USAGE = ("output_tokens", "cache_read_input_tokens", "input_tokens", "cache_creation_input_tokens")


def events(path):
    for line in path.open(encoding="utf-8", errors="ignore"):
        try:
            yield json.loads(line)
        except ValueError:
            pass


def short(model):
    parts = (model or "inherit").split("-")
    return parts[1] if parts[0] == "claude" and len(parts) > 1 else model or "inherit"


def scan(path, s, main):
    for e in events(path):
        m = e.get("message") or {}
        s["date"] = s["date"] or (e.get("timestamp") or "")[:10]
        if e.get("type") == "assistant":
            u = m.get("usage") or {}
            for k in USAGE:
                s[k] += u.get(k) or 0
            if not main:
                s["sub_seen"].setdefault(path.name, m.get("model"))
                continue
            s["turns"] += 1
            for c in m.get("content") or []:
                if not (isinstance(c, dict) and c.get("type") == "tool_use"):
                    continue
                n, i = c.get("name"), c.get("input") or {}
                if n == "Skill":
                    s["skills"][i.get("skill")] += 1
                elif n in ("Agent", "Task"):
                    s["agents"].append(i.get("model"))
                elif n == "Write":
                    s["lines"] += str(i.get("content", "")).count("\n")
                elif n == "Edit":
                    s["lines"] += str(i.get("new_string", "")).count("\n")
        elif e.get("type") == "user" and main:
            if e.get("isCompactSummary"):
                s["compactions"] += 1
                continue
            c = m.get("content")
            txt = c if isinstance(c, str) else " ".join(
                x.get("text", "") for x in c or [] if isinstance(x, dict) and x.get("type") == "text")
            if not e.get("isMeta") and txt.strip() and not txt.lstrip().startswith("<"):
                s["prompts"] += 1


def session(path):
    s = collections.defaultdict(int, date="", skills=collections.Counter(), agents=[], sub_seen={})
    scan(path, s, True)
    for sub in sorted((path.with_suffix("") / "subagents").glob("*.jsonl")):
        scan(sub, s, False)
    pool = [short(m) for m in s["sub_seen"].values()]  # transcript models, for agents without an explicit model
    models = collections.Counter(short(m) if m else (pool.pop(0) if pool else "inherit") for m in s["agents"])
    return {"date": s["date"], "project": path.parent.name, "session": path.stem[:8],
            "prompts": s["prompts"], "turns": s["turns"], "output": s["output_tokens"],
            "cache_read": s["cache_read_input_tokens"],
            "input": s["input_tokens"] + s["cache_creation_input_tokens"],
            "subagents": len(s["agents"]), "models": dict(models), "skills": dict(s["skills"]),
            "compactions": s["compactions"], "lines": s["lines"]}


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--root", default=str(Path.home() / ".claude" / "projects"))
    a.add_argument("--project")
    a.add_argument("--since")
    a.add_argument("--last", type=int)
    a.add_argument("--json", action="store_true")
    o = a.parse_args(argv)
    rows = [session(p) for p in Path(o.root).glob("*/*.jsonl") if not o.project or o.project in p.parent.name]
    rows = sorted((r for r in rows if r["date"] and r["date"] >= (o.since or "")), key=lambda r: r["date"])
    rows = rows[-o.last:] if o.last else rows
    if o.json:
        print(json.dumps(rows, indent=1))
        return 0
    print(f"{'date':10} {'project':18} {'sess':8} {'usr':>4} {'asst':>5} {'out':>8} {'cache_rd':>11} "
          f"{'in+cc':>9} {'subagents':24} {'cmp':>3} {'lines':>6}  skills")
    for r in rows:
        sub = f"{r['subagents']} (" + ", ".join(f"{k} {v}" for k, v in r["models"].items()) + ")" if r["models"] else "0"
        sk = ",".join(f"{k}x{v}" for k, v in r["skills"].items())
        print(f"{r['date']:10} {r['project'][-18:]:18} {r['session']:8} {r['prompts']:4} {r['turns']:5} {r['output']:8} "
              f"{r['cache_read']:11} {r['input']:9} {sub:24} {r['compactions']:3} {r['lines']:6}  {sk}")
    t = lambda k: sum(r[k] for r in rows)
    print(f"TOTAL {len(rows)} sessions: prompts {t('prompts')}, turns {t('turns')}, output {t('output')}, "
          f"cache_read {t('cache_read')}, in+cc {t('input')}, subagents {t('subagents')}, "
          f"compactions {t('compactions')}, lines {t('lines')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
