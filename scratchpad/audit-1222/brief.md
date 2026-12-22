Your prompt names your auditor id (written ID below), your three to five surfaces and the commit. Three independent teams (a, b, c) get this same brief on the same commit; each team is three auditors who split the surfaces (1, 2, 3). The owner will compare what the teams find, so work alone: do not read any other branch named claude/audit-*-1222, their files, or their sessions, and do not mention which model you are in any commit or file.

Repo braydenh563/tessellate. Start: `git fetch origin claude/hub-1219-ledger && git checkout -B claude/audit-ID-1222 COMMIT` (exactly that commit, do not merge later ones). Push only to claude/audit-ID-1222. No pull request. This is a findings-only job: change no app code, tests, LEDGER or docs. The only file you add is `scratchpad/audit-1222/ID.md`.

Read CLAUDE.md, then `.claude/skills/deep-audit/SKILL.md` and `checklist.md`, then each surface's scope in `.claude/agents/deep-audit-<surface>.md`. This brief wins where they differ (findings go in your file, not the LEDGER).

Take your surfaces one at a time, in the order given. The rest of the app belongs to your team's other two; a bug you trip over there still gets a line under `## elsewhere`. Do each surface yourself (at most one helper agent at a time, on your own model, high effort). Drive the running app with Playwright for everything a person can touch, at 1440 and 390 wide in both themes, on a seeded notebook you make; read the code for the rest. Look for: broken things, data loss, security and privacy (private notes, spaces, LAN), wrong or awkward AI and no-model answers, confusing or ugly UI, missing things a person would expect, slow paths, accessibility, copy. Then, for each surface, the thing you would build or remove that nobody has asked for, if you have a good one.

Quality over count. Reproduce every finding yourself before writing it; no guesses, no style nits a lint already covers, nothing you could not show to the owner. Before writing one, grep docs/roadmap/LEDGER.md: if it is already an open row, skip it.

File format, one line per finding under a `## <surface>` heading:
`- [high|medium|low] [bug|data|security|ai|ux|ui|a11y|copy|perf|missing|idea] <what is wrong, plain words> | repro: <steps> | measured: <number or exact output> | cause: <file:line> | fix: <one sentence>`
Start each surface with one line: what you drove, what you read, what you did not reach.

Commit and push after every surface (a finished surface must not be lost). There is no stop at any weekly usage percentage or plugin tier: the owner said "DONT STOP AT WEEKLY USAGE LIMITS UBTIL I TELL YOU TO PAUSE"; finish your surfaces. Do not run the full test suite. End with a `## Top ten` section ranking your findings by what matters most to the person using the app, push, and stop. Your last message: number of findings per severity, the surfaces finished, and the top three, in five lines.
