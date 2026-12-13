---
name: lean-gate
description: Measures a branch diff against the lean rules and fixes what it finds, before push or merge request and at the end of an implementation. Use when the user says "lean gate", "before MR", "before push", "vor dem push prüfen", "ist das schlank genug", "zu viel Code?", or when a review complained about missing reuse, duplicated code, too many comments, unused config options or oversized commits.
compatibility: Needs python 3.9+ and git. The ponytail-review skill and, if installed, Matt Pocock's code-review skill are used for the reading part.
---

# Lean gate

A real review once rejected a delivery for little reuse, copied blocks, 368 comment lines in one class, config options nobody set and two huge commits. Most of that is countable, so a script counts it first and costs no tokens. Reading comes second and only for what a script cannot see.

```
python "${CLAUDE_SKILL_DIR}/scripts/lean_check.py" [BASE] [--budget N] --libs
```

BASE defaults to the branch start. `--libs` also compares against the libraries registered for `reuse-scan`. Add `--json` for the full lists.

## Steps

1. **Run the check.** Take N from a `Budget: N prod lines` line in the spec or ticket if there is one (written by `scope-cut`); without it, leave `--budget` out.
   Done when you have the summary line and the findings list.

2. **Work through every finding.** Prefer deleting or reusing over explaining:
   - *Duplicate block*: call the code it copies (`file:line` after `<-`) or move both to one helper. A `lib:` hit means the library already has it: use it and delete your copy.
   - *Budget exceeded / large commit*: find what can go (see step 3); do not split commits at the end, that is what `commit-slice` is for while you work.
   - *Comment ratio*: delete comments that restate the code; keep the ones that say why.
   - *Single-use type*: inline it, unless a second user exists in the plan.
   - *Unset config option*: delete the option and its default, or add it to a config file if it is really needed.
   Justify a finding you keep in one line (what it is, why it stays).
   Done when each finding is fixed or has its one-line reason.

3. **Read for what the script misses**, in the same diff:
   - thin wrappers around library classes (call the library directly);
   - a canonical helper exists but was bypassed (Grep for the verb in the repo and in `reuse-scan` hits);
   - files that grew past 1,000 lines.

4. **Run one reviewer, not three.** Invoke `ponytail-review` on the diff. If Matt Pocock's `code-review` skill is installed, run only its spec-compliance check. Skip the built-in `/code-review`: it overlaps.

5. **Re-run the check** after the fixes and report.
   Done when there is a report with the numbers (before/after summary line), no hard failure is left, and every warning is fixed or justified.

## Hard failures (exit 1)

Budget exceeded by more than 20%, any commit adding more than 1,000 prod and test lines (over 400 is a warning), at least one duplicate block of added prod code. Everything else is a warning. The thresholds are constants at the top of the script.

## Gotchas

- The Stop hook prints the summary line after each turn when code changed; it never blocks. The git guard runs the same check on every `git push` by the agent and denies the push on a hard failure: fix it here, or explain to the user why it stays and let them push.
- A branch that merged main in shows main's commits too, so commit sizes and the diff can be inflated. Pass BASE explicitly (`git merge-base HEAD origin/main`) or rebase first.
- Duplicate detection compares 6 consecutive normalized lines (imports, braces and comments dropped, at least 100 characters). Field lists and getters can match without being worth extracting: justify and move on.
- Single-use types count word occurrences in prod files. Types used only through reflection, config strings or generated code look unused.
- Unset config options are found only through `@SerializedName`, `@JsonProperty`, `@JsonAlias` and `@Value` annotations: the name must appear in no config or data file (json, yaml, properties, toml, ini, xml, also under test resources). Options without annotation, set only in code, or in files over 1 MB are not seen or reported wrongly.
- Commit size counts only added prod and test lines, so cleanup commits that delete a lot pass. Calibrated on the MAS history: the rejected delivery had a 26,995-line commit, ordinary human commits stay under about 1,000.
- Comment ratio compares added lines with the rest of the repo in the same languages. Javadoc-heavy repos have a high baseline, so the warning needs more than twice the repo ratio and at least 12%.
