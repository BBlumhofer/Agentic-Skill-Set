---
name: reuse-scan
description: Finds existing code to reuse before new code is written, searching the house libraries across repos (Java, SARL, Python sources and Maven jars) plus the current repo. Use before adding a new class, module, helper, wrapper, client, parser or message type; when planning tickets or a spec; and when the user asks "gibt es das schon", "was können wir wiederverwenden", "reuse", or a reviewer complains that existing libraries were not used.
compatibility: Needs python 3.9+ and git. javap (any JDK) adds method names for jars.
---

# Reuse scan

The house libraries live in other repos than the one you are editing, so searching only this repo misses them. That gap is exactly how a feature once got rejected in review: it rebuilt HTTP, OPC UA, AAS-browsing and bidding helpers that already existed in the team's libraries.

The index script answers in one call. Read only the files of hits you will actually use; never browse a library to "get a feel" for it.

```
python "${CLAUDE_SKILL_DIR}/scripts/reuse_index.py" query <terms> [-k 10]
```

## Steps

1. **List the building blocks** you are about to write: one line each, named by what they do (e.g. "read idShort from submodel element", "subscribe to OPC UA data change", "send bid message").
   Done when every new class, helper or message type of the planned change is on the list.

2. **Query each block** with 3–6 terms: the domain nouns plus the verb, in English, and the German term too if the code base uses German names. Run one query per block; run them in a single batch when there are several.
   The search matches words, not meaning. When no hit scores above ~15, query again in the vocabulary the library would use: the standard's terms (AAS: shell, submodel, submodel element collection, idShort; OPC UA: node, subscribe, data change; negotiation: bid, offer, tender, award) and the names the surrounding code already uses. A miss on both queries is a real signal that the block is new.
   If the output says the index is empty, ask the user which library repos and jar folders to register, then run `reuse_index.py add <paths>` (see Setup).
   Done when every block has been queried.

3. **Check the promising hits.** Open the file at the given line (or, for a jar hit, find its usages in this repo or the pre-feature code with Grep) and confirm it does the job. Use it the way existing callers use it.
   Done when every block is marked reused or new.

4. **Report** before writing code, in this form:

   | Block | Decision |
   |---|---|
   | subscribe to data change | reuse `OPCUA_SimpleClient.subscribe_to_data_change` (opcua-client) |
   | storage bid message | new, because: no bid type with slot id; extends `Bidder` |

   A "new" row names the closest hit and why it does not fit. A thin wrapper around a hit is not a reason for "new": call the hit directly.

## Setup

The index lives in `~/.lean-stack` (override with `LEAN_STACK_HOME`) and is shared across repos.

- `reuse_index.py add <dir-or-jar>...` registers and indexes. A folder of jars (e.g. `~/.m2/repository/sf/kl`) keeps the newest version of each artifact; build output, venvs and tests are skipped.
- `reuse_index.py build` re-indexes everything; run it when the user says the libraries changed or `list` shows an old index.
- `reuse_index.py list` shows registered libraries and index dates.
- `query --repo none` skips the live index of the current repo; `--repo <dir>` indexes another one.

## Gotchas

- Hits from a jar show signatures without parameter names and no docs. Check the library's source repo or existing callers before relying on the exact semantics.
- The same symbol in source and jar is shown once; the jar version is what the build actually links against, so confirm the method exists in the version in `pom.xml`/`requirements.txt`.
- Python test files and `src/test` are not indexed on purpose. Shared test helpers have to be found with Grep.
- Low scores (under ~10) are usually word overlap, not a match.
