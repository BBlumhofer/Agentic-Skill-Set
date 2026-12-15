"""Unit tests on small fixtures. Run: python -m unittest discover tests"""
import importlib.util, io, json, os, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "plugins" / "lean-stack"

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

ri = load("reuse_index", ROOT / "skills/reuse-scan/scripts/reuse_index.py")
guard = load("git_guard", ROOT / "hooks/git_guard.py")
ss = load("session_stats", ROOT / "scripts/session_stats.py")
LC_PATH = ROOT / "skills/lean-gate/scripts/lean_check.py"
lc = load("lean_check", LC_PATH)

JAVA = """package sf.kl.demo;
/** Thin HTTP client for the AAS server. */
public class HttpClient {
    private void hidden() {}
    /** Sends a POST request. */
    public Response executePostRequest(String endpoint, String value) {
        if (x) { return null; }
    }
}
"""
SARL = """agent CarrierHolon {
    def send_bid(slot : String) { }
    private def internal { }
}
"""
PY = '''
def browse_by_id_short(elements, id_short):
    """Find a submodel element by idShort."""

def _private(): pass

class OpcUaClient:
    """Small OPC UA client."""
    def subscribe_data_change(self, node, cb): pass
    def _helper(self): pass
'''

class ReuseIndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        lib = Path(self.tmp.name, "lib")
        (lib / "src/main/java").mkdir(parents=True)
        (lib / "src/main/java/HttpClient.java").write_text(JAVA)
        (lib / "agents").mkdir()
        (lib / "agents/CarrierHolon.sarl").write_text(SARL)
        (lib / "pkg").mkdir()
        (lib / "pkg/aas.py").write_text(PY)
        (lib / "tests").mkdir()
        (lib / "tests/test_aas.py").write_text("def test_should_not_be_indexed(): pass\n")
        (lib / "target").mkdir()
        (lib / "target/Gen.java").write_text("public class Generated {}\n")
        self.lib = lib

    def tearDown(self):
        self.tmp.cleanup()

    def names(self):
        return {(e["kind"], e["owner"], e["name"]) for e in ri.index_tree(self.lib)}

    def test_extracts_public_symbols_only(self):
        n = self.names()
        self.assertIn(("class", "", "HttpClient"), n)
        self.assertIn(("method", "HttpClient", "executePostRequest"), n)
        self.assertIn(("agent", "", "CarrierHolon"), n)
        self.assertIn(("method", "CarrierHolon", "send_bid"), n)
        self.assertIn(("function", "", "browse_by_id_short"), n)
        self.assertIn(("method", "OpcUaClient", "subscribe_data_change"), n)
        for hidden in ("hidden", "internal", "_private", "_helper", "test_should_not_be_indexed", "Generated", "return"):
            self.assertFalse(any(x[2] == hidden for x in n), hidden)

    def test_javadoc_first_sentence(self):
        e = next(e for e in ri.index_tree(self.lib) if e["name"] == "executePostRequest")
        self.assertEqual(e["doc"], "Sends a POST request.")
        self.assertEqual(e["line"], 6)

    def test_tokens_split_camel_and_snake(self):
        self.assertEqual(ri.tokens("OPCUA_SimpleClient browse_by_idShort"),
                         ["opcua", "simple", "client", "browse", "by", "id", "short"])

    def test_query_ranks_need_to_symbol(self):
        top = ri.rank(ri.index_tree(self.lib), "post http request", 3)
        self.assertEqual(top[0][1]["name"], "executePostRequest")
        top = ri.rank(ri.index_tree(self.lib), "subscribe opc ua data change", 3)
        self.assertEqual(top[0][1]["name"], "subscribe_data_change")

    def test_add_and_query_end_to_end(self):
        os.environ["LEAN_STACK_HOME"] = str(Path(self.tmp.name, "home"))
        mod = load("reuse_index_e2e", ROOT / "skills/reuse-scan/scripts/reuse_index.py")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(mod.main(["add", str(self.lib)]), 0)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(mod.main(["query", "browse", "id", "short", "--repo", "none"]), 0)
        self.assertIn("browse_by_id_short", out.getvalue())
        del os.environ["LEAN_STACK_HOME"]

class GitGuardTest(unittest.TestCase):
    def decide(self, cmd, cwd=None):
        return guard.check(cmd, cwd)[0]

    def test_force_push_denied(self):
        for cmd in ("git push --force", "git push -f origin feat", "git push --force-with-lease origin x",
                    "git push origin +feat", "git -C ../mas push -uf origin x", "cd x && git push --mirror",
                    "\"C:/Program Files/Git/bin/git.exe\" push --force", "& git push -f", "GIT_TRACE=1 git push -f"):
            self.assertEqual(self.decide(cmd), "deny", cmd)

    def test_main_needs_ask(self):
        for cmd in ("git push origin main", "git push origin HEAD:main", "git push origin feat:refs/heads/master",
                    "git push --all origin", "git reset --hard HEAD~1"):
            self.assertEqual(self.decide(cmd), "ask", cmd)

    def test_harmless_allowed(self):
        for cmd in ("git push origin feature-x", "git push -u origin dev-carrier", "git push origin --delete old-v2",
                    "git status", "echo git push --force-ish", "git log --format=%f", "git reset --soft HEAD~1"):
            self.assertIsNone(self.decide(cmd), cmd)

    def test_implicit_push_from_main(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "init", "-q", "-b", "main", d], check=True)
            self.assertEqual(self.decide("git push", d), "ask")
            self.assertEqual(self.decide("git push origin HEAD", d), "ask")
            subprocess.run(["git", "-C", d, "checkout", "-q", "-b", "feat"], check=True)
            self.assertIsNone(self.decide("git push", d))

    def test_hook_protocol(self):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push --force"}, "cwd": "."})
        r = subprocess.run([sys.executable, str(ROOT / "hooks/git_guard.py")], input=payload,
                           capture_output=True, text=True)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual((r.returncode, out["permissionDecision"]), (0, "deny"))
        r = subprocess.run([sys.executable, str(ROOT / "hooks/git_guard.py")], input="not json",
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))

class StructureTest(unittest.TestCase):
    def frontmatter(self, path):
        head = path.read_text(encoding="utf-8").split("---", 2)
        self.assertGreaterEqual(len(head), 3, path)
        meta = dict(l.split(":", 1) for l in head[1].strip().splitlines() if ":" in l and not l.startswith(" "))
        return {k.strip(): v.strip() for k, v in meta.items()}, head[2]

    def test_skills(self):
        skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
        auto = {"reuse-scan", "lean-gate", "why"}
        manual = {"scope-cut", "statechart", "model-check", "create-verification", "interrogate", "arena",
                  "swarm", "show-me-your-work", "blast-radius", "babysit-mr", "make-mr-easy-to-review",
                  "fix-merge-conflicts", "correct"}
        # Vendored as-is (see THIRD_PARTY.md); only name and description are checked.
        vendored = {"ponytail", "ponytail-review", "ponytail-audit", "ponytail-debt", "ponytail-help", "humanizer",
                    "ask-matt", "codebase-design", "diagnosing-bugs", "domain-modeling", "grill-me", "grill-with-docs",
                    "grilling", "handoff", "implement", "implement-spec", "improve-codebase-architecture", "pr",
                    "prototype", "research", "retro", "setup-matt-pocock-skills", "spec-review", "tdd", "teach",
                    "to-questionnaire", "to-spec", "to-tickets", "triage", "wait-what", "wayfinder", "wizard",
                    "writing-for-agents"}
        self.assertEqual({p.parent.name for p in skills}, auto | manual | vendored)
        for p in skills:
            meta, body = self.frontmatter(p)
            self.assertEqual(meta.get("name"), p.parent.name, p)
            self.assertTrue(meta.get("description"), p)
            if p.parent.name in vendored:
                continue
            self.assertLess(len(body.split()), 700, p)
            self.assertEqual(str(meta.get("disable-model-invocation", "")).lower() == "true", p.parent.name in manual, p)
        always_loaded = sum(len(self.frontmatter(p)[0]["description"].split()) for p in skills if p.parent.name in auto)
        self.assertLess(always_loaded, 200)

    def test_cost_gate(self):
        for name in ("interrogate", "arena", "swarm"):
            body = self.frontmatter(ROOT / "skills" / name / "SKILL.md")[1].lower()
            self.assertIn("cost", body, name)
            self.assertRegex(body, r"\byes\b", name)

    def test_agents(self):
        agents = sorted((ROOT / "agents").glob("*.md"))
        self.assertGreaterEqual(len(agents), 2)
        for p in agents:
            meta, _ = self.frontmatter(p)
            self.assertEqual(meta.get("name"), p.stem, p)
            self.assertTrue(meta.get("description") and meta.get("model"), p)


def block(tag, n=8):
    return "".join(f"        int {tag}{i} = compute(argument{i}) + other{tag}{i};\n" for i in range(n))

def java(name, body="", extra=""):
    return f"public class {name} {{\n    void run() {{\n{body}    }}\n{extra}}}\n"

class LeanCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name, "repo")
        self.d.mkdir()
        self.git("init", "-q", "-b", "main")
        self.commit({"src/main/java/Existing.java": java("Existing", block("e")),
                     "src/main/resources/app.json": '{"Present": 1}\n'}, "base")
        self.git("checkout", "-q", "-b", "feat")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                       cwd=self.d, check=True, capture_output=True)

    def write(self, files):
        for name, text in files.items():
            f = self.d / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")

    def commit(self, files, msg="step"):
        self.write(files)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def run_check(self, *a, libs=False, budget=None):
        base = lc.resolve_base(str(self.d), None)
        return lc.analyze(str(self.d), base, None, budget, libs)

    def cli(self, *args, cwd=None, stdin=""):
        return subprocess.run([sys.executable, str(LC_PATH), *args], cwd=cwd or self.d, input=stdin,
                              capture_output=True, text=True)

    def test_base_is_tracked_mr_target_not_main(self):
        self.commit({"src/main/java/Review.java": java("Review", block("r", 3))}, "mr target work")
        self.git("checkout", "-q", "-b", "stacked")
        self.commit({"src/main/java/Mine.java": java("Mine", block("m", 2))})
        main_base = lc.resolve_base(str(self.d), None)
        self.git("branch", "-q", "-u", "feat")
        for head in (None, "HEAD"):
            base = lc.resolve_base(str(self.d), head)
            self.assertNotEqual(base, main_base)
            self.assertEqual(lc.analyze(str(self.d), base, head, None, False)["loc"]["prod"], [6, 0])

    def test_classification_counts_committed_and_uncommitted(self):
        self.commit({"src/main/java/Foo.java": java("Foo", block("f", 3)),
                     "src/test/java/FooTest.java": java("FooTest", block("t", 2)),
                     "docs/notes.md": "a\nb\n"})
        self.write({"src/main/resources/x.json": "[1,\n2,\n3]\n", "src/main/java/Untracked.java": java("Untracked")})
        loc = self.run_check()["loc"]
        self.assertEqual(loc["prod"], [7 + 4, 0])
        self.assertEqual(loc["test"], [2 + 4, 0])
        self.assertEqual((loc["data"], loc["docs"]), ([3, 0], [2, 0]))
        self.assertEqual(lc.classify("src/foo.test.ts"), "test")
        self.assertEqual(lc.classify("tests/test_a.py"), "test")
        self.assertEqual(lc.classify("a/FooTests.cs"), "test")
        self.assertEqual(lc.classify("a/uv.lock"), "data")

    def test_duplicates_within_diff_and_against_repo(self):
        self.commit({"src/main/java/A.java": java("A", block("x")), "src/main/java/B.java": java("B", block("x")),
                     "src/main/java/C.java": java("C", block("e"))})
        dups = self.run_check()["dups"]
        by_path = {d["path"]: d["where"] for d in dups}
        self.assertTrue(by_path["src/main/java/B.java"].startswith("added src/main/java/A.java"))
        self.assertTrue(by_path["src/main/java/C.java"].startswith("src/main/java/Existing.java"))
        self.assertNotIn("src/main/java/A.java", by_path)

    def test_duplicates_against_libraries_only_with_libs(self):
        lib = Path(self.tmp.name, "lib")
        lib.mkdir()
        (lib / "Lib.java").write_text(java("Lib", block("z")))
        home = Path(self.tmp.name, "home")
        home.mkdir()
        (home / "libraries.txt").write_text(f"{lib}\n{lib}/missing.jar\n")
        os.environ["LEAN_STACK_HOME"] = str(home)
        try:
            self.commit({"src/main/java/D.java": java("D", block("z"))})
            self.assertEqual(self.run_check()["dups"], [])
            dups = self.run_check(libs=True)["dups"]
            self.assertIn("Lib.java", dups[0]["where"])
        finally:
            del os.environ["LEAN_STACK_HOME"]

    def test_trivial_repetition_is_not_a_duplicate(self):
        imports = "".join(f"import a.b.C{i};\n" for i in range(8))
        self.commit({"src/main/java/E.java": imports + java("E", "        a();\n"), "src/main/java/F.java": imports + java("F")})
        self.assertEqual(self.run_check()["dups"], [])

    def test_comment_ratio(self):
        body = "".join(f"        // explain step {i}\n        step{i}();\n" for i in range(10))
        self.commit({"src/main/java/G.java": java("G", body)})
        c = self.run_check()["comments"]
        self.assertGreater(c["added"], 0.4)
        self.assertEqual(c["repo"], 0)
        self.assertEqual(lc.comment_flags(['"""doc', "more", '"""', "x = 1", "# c"], "py"), [1, 1, 1, 0, 1])
        self.assertEqual(lc.comment_flags(["/* a", "b", "*/", "c();", "// d"], "java"), [1, 1, 1, 0, 1])

    def test_single_use_type(self):
        self.commit({"src/main/java/Lonely.java": java("Lonely"), "src/main/java/Shared.java": java("Shared"),
                     "src/main/java/U1.java": java("U1", "        new Shared();\n"),
                     "src/main/java/U2.java": java("U2", "        new Shared();\n"),
                     "src/test/java/LonelyTest.java": java("LonelyTest", "        new Lonely();\n")})
        names = {t["name"] for t in self.run_check()["single_use"]}
        self.assertIn("Lonely", names)
        self.assertNotIn("Shared", names)

    def test_unset_config_option(self):
        decl = '    @SerializedName("MaxWidgets") int a;\n    @SerializedName("Present") int b;\n'
        self.commit({"src/main/java/Cfg.java": java("Cfg", "", decl)})
        self.assertEqual([o["key"] for o in self.run_check()["unset_options"]], ["MaxWidgets"])

    def test_commit_size_flags_and_exit_codes(self):
        self.commit({"src/main/java/Big.java": java("Big", "".join(f"        call{i}(x{i});\n" for i in range(450)))}, "mid")
        r = self.run_check()
        self.assertEqual((r["commits_warn"], r["commits_hard"], r["status"]), (1, 0, "WARN"))
        self.assertEqual(self.cli().returncode, 0)
        self.commit({"src/main/java/Huge.java": java("Huge", "".join(f"        other{i}(y{i});\n" for i in range(1050)))}, "huge")
        r = self.cli("--summary")
        self.assertEqual(r.returncode, 1)
        self.assertIn("1 commits >1000", r.stdout)
        self.assertTrue(r.stdout.strip().endswith("FAIL"))
        self.assertEqual(self.cli("--budget", "100", "--summary").returncode, 1)
        self.git("rm", "-q", "src/main/java/Huge.java")
        self.git("commit", "-q", "-m", "cleanup")
        self.assertEqual(self.run_check()["commits"][0]["lines"], 0)

    def test_push_gate(self):
        self.commit({"src/main/java/Small.java": java("Small", "        call(x);\n")})
        self.assertIsNone(guard.check("git push origin feat", str(self.d))[0])
        self.commit({"src/main/java/Huge.java": java("Huge", "".join(f"        other{i}(y{i});\n" for i in range(1050)))}, "huge")
        decision, reason = guard.check("git push -u origin feat", str(self.d))
        self.assertEqual(decision, "deny")
        self.assertIn("over 1000", reason)
        os.environ["LEAN_STACK_PUSH_GATE"] = "0"
        try:
            self.assertIsNone(guard.check("git push origin feat", str(self.d))[0])
        finally:
            del os.environ["LEAN_STACK_PUSH_GATE"]
        self.assertEqual(guard.check("git push --force origin feat", str(self.d))[0], "deny")

    def test_budget_hard_over_twenty_percent(self):
        self.commit({"src/main/java/H.java": java("H", block("h", 10))})
        self.assertEqual(self.run_check(budget=10)["status"], "FAIL")
        self.assertEqual(self.run_check(budget=13)["hard"], [])
        self.assertIn("budget 13 OVER", lc.summary(self.run_check(budget=13)))

    def test_json_and_head_mode_ignore_working_tree(self):
        self.commit({"src/main/java/I.java": java("I", block("i"))})
        self.write({"src/main/java/Dirty.java": java("Dirty", block("d", 50))})
        out = json.loads(self.cli("main", "--head", "HEAD", "--json").stdout)
        self.assertEqual(out["loc"]["prod"][0], 12)
        self.assertEqual(out["head"], "HEAD")

    def test_no_base_on_main_is_graceful(self):
        self.git("checkout", "-q", "main")
        r = self.cli()
        self.assertEqual(r.returncode, 2)
        self.assertIn("no base", r.stderr)

    def test_hook_silent_without_code_then_json(self):
        r = self.cli("--hook", stdin="{}")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.commit({"docs/x.md": "hello\n"})
        self.assertEqual(self.cli("--hook", stdin="{}").stdout, "")
        self.write({"src/main/java/J.java": java("J", block("j"))})
        r = self.cli("--hook", stdin="{}")
        self.assertEqual(r.returncode, 0)
        msg = json.loads(r.stdout)
        self.assertEqual(list(msg), ["systemMessage"])
        self.assertTrue(msg["systemMessage"].startswith("lean_check: prod +"))

    def test_hook_never_breaks_the_session(self):
        with tempfile.TemporaryDirectory() as plain:
            r = self.cli("--hook", cwd=plain, stdin="not json")
            self.assertEqual((r.returncode, r.stdout), (0, ""))
        (self.d / ".git" / "HEAD").write_text("garbage")
        r = self.cli("--hook", stdin="\x00\xff")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

class SessionStatsTest(unittest.TestCase):
    def ev(self, kind, **kw):
        return {"type": kind, "timestamp": "2026-12-01T10:00:00Z", **kw}

    def asst(self, out, *tools, model="claude-opus-4-1"):
        content = [{"type": "tool_use", "name": n, "input": i} for n, i in tools]
        usage = {"input_tokens": 1, "output_tokens": out, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 10}
        return self.ev("assistant", message={"model": model, "usage": usage, "content": content})

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        proj = root / "-repos-alpha"
        (proj / "s1234567-x" / "subagents").mkdir(parents=True)
        (root / "-repos-beta").mkdir()
        user = lambda c, **kw: self.ev("user", message={"content": c}, **kw)
        lines = [
            user("do it"), user("<command-name>x</command-name>"), user("meta", isMeta=True),
            user([{"type": "tool_result", "content": "ok"}]),
            user("summary", isCompactSummary=True),
            self.asst(5, ("Skill", {"skill": "lean-gate"}), ("Write", {"content": "a\nb\n"}),
                      ("Edit", {"new_string": "c\n"})),
            self.asst(7, ("Agent", {"model": "haiku"}), ("Agent", {}), ("Skill", {"skill": "lean-gate"})),
        ]
        (proj / "s1234567-x.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
        (proj / "s1234567-x" / "subagents" / "agent-1.jsonl").write_text(
            json.dumps(self.asst(3, model="claude-sonnet-5-5")), encoding="utf-8")
        (root / "-repos-beta" / "b0000000.jsonl").write_text(json.dumps(user("hi")), encoding="utf-8")
        self.root = root

    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            ss.main(["--root", str(self.root), "--json", *args])
        return json.loads(out.getvalue())

    def test_counts(self):
        r = self.run_cli("--project", "alpha")
        self.assertEqual(len(r), 1)
        r = r[0]
        self.assertEqual((r["prompts"], r["turns"], r["compactions"], r["lines"]), (1, 2, 1, 3))
        self.assertEqual((r["output"], r["cache_read"], r["input"]), (15, 300, 33))
        self.assertEqual((r["subagents"], r["models"]), (2, {"haiku": 1, "sonnet": 1}))
        self.assertEqual(r["skills"], {"lean-gate": 2})

    def test_filter_and_table(self):
        self.assertEqual(len(self.run_cli()), 2)
        self.assertEqual(self.run_cli("--since", "2027-01-01"), [])
        out = io.StringIO()
        with redirect_stdout(out):
            ss.main(["--root", str(self.root)])
        self.assertIn("2 (haiku 1, sonnet 1)", out.getvalue())
        self.assertIn("TOTAL 2 sessions", out.getvalue())


if __name__ == "__main__":
    unittest.main()
