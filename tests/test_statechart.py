"""Unit tests for tlc_run.py parsing; no java needed. Run: python -m unittest tests.test_statechart"""
import importlib.util, unittest
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "plugins/lean-stack/skills/statechart/scripts/tlc_run.py"
spec = importlib.util.spec_from_file_location("tlc_run", P)
tlc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tlc)

OK = "Model checking completed. No error has been found.\n12 states generated, 7 distinct states found, 0 states left on queue.\n"
INV = """Error: Invariant NoDouble is violated.
Error: The behavior up to this point is:
State 1: <Initial predicate>
/\\ owner = "none"
/\\ pc = "idle"

State 2: <Reserve line 10, col 5 to line 12, col 9 of module M>
/\\ owner = "a1"
/\\ pc = "idle"

State 3: <Reserve line 10, col 5 to line 12, col 9 of module M>
/\\ owner = "a2"
/\\ pc = "idle"

14 states generated, 9 distinct states found, 3 states left on queue.
"""
DEAD = "Error: Deadlock reached.\nState 1: <Initial predicate>\n/\\ x = 0\n\n3 states generated, 2 distinct states found, 0 states left on queue.\n"
ERR = "Parsing or semantic analysis failed.\nSemantic error: unknown operator Foo\n"


class T(unittest.TestCase):
    def test_ok(self):
        r = tlc.parse_output(OK)
        self.assertEqual((r["result"], r["total"], r["distinct"], r["trace"]), ("ok", 12, 7, []))

    def test_invariant_trace(self):
        r = tlc.parse_output(INV)
        self.assertEqual((r["result"], r["name"], r["distinct"]), ("invariant", "NoDouble", 9))
        self.assertEqual([a for a, _ in r["trace"]], ["Init", "Reserve", "Reserve"])
        rows = tlc.changed_vars(r["trace"])
        self.assertEqual(rows[2][2], {"owner": '"a2"'})
        chart = tlc.trace_mermaid(r["trace"], "invariant Safe violated")
        self.assertIn('S2 -->|"Reserve"| S3', chart)
        self.assertIn('X{"invariant Safe violated"}', chart)
        self.assertIn("| 3 | Reserve | owner =", tlc.report_md(r))

    def test_deadlock(self):
        self.assertEqual(tlc.parse_output(DEAD)["result"], "deadlock")

    def test_error(self):
        self.assertEqual(tlc.parse_output(ERR)["result"], "error")

    def test_dot(self):
        dot = 'digraph g {\n1 [label="a"];\n2 [label="b"];\n1 -> 2 [label="Go"];\n}'
        self.assertIn('N0 -->|"Go"| N1', tlc.dot_to_mermaid(dot))


if __name__ == "__main__":
    unittest.main()
