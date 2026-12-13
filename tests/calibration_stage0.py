"""Stage 0 calibration: do needs from the failed carrier-management review find the library symbol
the reviewer expected? No agent, no tokens. Builds a throwaway index of the local libraries.

  python tests/calibration_stage0.py [library paths...]

Default paths are the ones on the laptop; pass others on the dev machine. Exit 1 if a case misses.
"""
import io, os, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path

DEFAULT_LIBS = ["~/source/repos/agent_transfer/javalibraries/aasmodel", "~/.m2/repository/sf/kl"]

# (need in plain words, retry in the library's vocabulary as SKILL.md step 2 asks, symbol the review expected)
# A hit on the retry counts as a pass: lexical search cannot bridge "price" -> "bid" by itself.
CASES = [
    ("subscribe to opc ua node data change", "", "OPCUA_SimpleClient"),
    ("http request client get post", "", "HttpClient"),
    ("browse submodel element by idShort path", "", "Browser"),
    ("parse storage constraint of capability", "", "StorageConstraint"),
    ("read and write named values in a submodel element collection",
     "submodel element collection get set value key", "KeyValueContainer"),
    ("offer a price for a free storage slot", "bid offer negotiation tender", "Negotiation"),
    ("build an asset administration shell with submodels", "aas shell submodel factory create", "ShellMetamodelFactory"),
]

def main():
    libs = [str(Path(p).expanduser()) for p in (sys.argv[1:] or DEFAULT_LIBS)]
    libs = [p for p in libs if Path(p).exists()]
    if not libs:
        print("no library paths found, skipped")
        return 0
    with tempfile.TemporaryDirectory() as home:
        os.environ["LEAN_STACK_HOME"] = home
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/lean-stack/skills/reuse-scan/scripts"))
        import reuse_index as ri
        with redirect_stdout(io.StringIO()):
            ri.main(["add", *libs])
        entries = []
        for lib in ri.libraries():
            import json
            entries += json.loads(ri.index_file(lib).read_text(encoding="utf-8"))["entries"]
        def rank_of(query, expected):
            hits = [i for i, (_, e) in enumerate(ri.rank(entries, query, 5), 1)
                    if expected in (e["owner"], e["name"]) or e["sig"].endswith("." + expected)]
            return hits[0] if hits else None
        first = retry = misses = 0
        for need, vocab, expected in CASES:
            r1 = rank_of(need, expected)
            r2 = None if r1 or not vocab else rank_of(vocab, expected)
            first += bool(r1); retry += bool(r2); misses += not (r1 or r2)
            how = f"rank {r1}" if r1 else (f"retry rank {r2}" if r2 else "MISS")
            print(f"{how:14}  {expected:22}  <- {need}")
        print(f"first query {first}/{len(CASES)}, after retry {first + retry}/{len(CASES)} in top 5; "
              f"{len(entries)} symbols from {len(libs)} libraries")
        return 1 if misses else 0

if __name__ == "__main__":
    sys.exit(main())
