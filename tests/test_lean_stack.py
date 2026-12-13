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

if __name__ == "__main__":
    unittest.main()
