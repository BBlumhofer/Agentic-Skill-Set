# Third-party notices

The skills `why`, `statechart`, `model-check`, `create-verification`, `interrogate`, `arena`, `swarm`, `show-me-your-work`, `blast-radius`, `babysit-mr`, `make-mr-easy-to-review`, `fix-merge-conflicts` and `correct` are adapted from pstack (https://github.com/michael-denyer/pstack-claude, originally https://github.com/cursor/plugins/tree/main/pstack). They were rewritten for this plugin: GitLab instead of GitHub, no pstack router or model sheet, cost gates on the multi-run skills, and a smaller TLC runner instead of pstack's statechart pipeline.

pstack is under the MIT License:

> MIT License
>
> Copyright (c) 2026 Lauren Tan
> Copyright (c) 2026 Michael Denyer
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Vendored skills

These skills are copied unchanged, apart from slash commands now spelled `/lean-stack:<name>`. They live in this plugin so that every personal skill shows up under the `lean-stack:` prefix.

- From Matt Pocock's skills (https://github.com/mattpocock/skills, MIT License, Copyright (c) 2026 Matt Pocock), via `agent_transfer/.claude/skills`: `ask-matt`, `codebase-design`, `diagnosing-bugs`, `domain-modeling`, `grill-me`, `grill-with-docs`, `grilling`, `handoff`, `implement`, `implement-spec`, `improve-codebase-architecture`, `pr`, `prototype`, `research`, `retro`, `setup-matt-pocock-skills`, `spec-review`, `tdd`, `teach`, `to-questionnaire`, `to-spec`, `to-tickets`, `triage`, `wait-what`, `wayfinder`, `wizard`, `writing-for-agents`. `spec-review` is Pocock's `code-review`, renamed, and the other skills refer to it by that name. The permission notice is the MIT text quoted above, with Matt Pocock as copyright holder.
- ponytail, `ponytail-review`, `ponytail-audit`, `ponytail-debt`, `ponytail-help`: MIT License, Copyright (c) 2026 DietrichGebert. The license is in each skill folder. `disable-model-invocation: true` is set on audit, debt and help.
- `humanizer`: MIT License, Copyright (c) 2025 Siqi Chen. The license is in its folder. `context: fork` is set.
