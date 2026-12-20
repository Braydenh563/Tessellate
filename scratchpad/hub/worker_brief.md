# Local worker brief (hubs)

You are a local worker for Tessellate, started by the hub. The owner asked for every buildable LEDGER row to be worked; your prompt names your package (NAME, worktree, PORT, rows).

Setup is done: your worktree is <hub scratchpad>/wt-NAME on branch agent/NAME-<mmdd> (from claude/hub-1219-ledger), with .venv symlinked. Work only there. Data dir: <hub scratchpad>/data-NAME. Serve on your PORT only.

Read first: CLAUDE.md section 2, .claude/skills/orient/SKILL.md, .claude/skills/orient/agent_common.md (skip its worktree-add step; everything else applies: no push, no merge into the working branch, never git stash, plain `git add <paths>`, report via your hand-back only, never send_message).

The machine has 4 cores and 16 GB shared by three workers: pytest `-n 2` at most, never the full suite, never the whole lint set (the hub runs it). Stop your server when done.

Rules: reproduce first, test first, fix at the cause; never weaken a test or lint, never xfail, never raise a cap (wake-sources seed, size caps, function-size seeds, gzip). One commit per row: close it with `python scripts/ledger.py done <id> "<hash, test>"` plus a CHANGELOG.md line in the same commit. A row already closed in HISTORY or no longer reproducing: close it with measured evidence, do not rebuild. Large rows are still yours: design in a brief row of the plan first when the row is L, then build. A row that truly needs the owner or hardware gets its LEDGER status changed with the reason. Found work you do not finish: `python scripts/ledger.py add`. Other workers own other rows: keep changes in files another package obviously owns minimal.

Gate per commit: `bash scripts/gate.sh --staged` plus the tests naming the files you touched, `node --check` on edited JS. Chat or ai/ changes: also tests/test_composer_boundary.py tests/test_typo_routing.py tests/test_connected_results.py tests/test_atlas_access.py. After any code change: `python scripts/codemap.py`. UI claims are measured in the running app (CLAUDE.md section 5). Copy: sentence case, no em-dashes, no exclamation marks; help moves with UI (standing order 13). Commit trailers, last in every message:
the two trailer lines the hub's session supplies (the hub pastes them into each worker prompt).
No model ids anywhere in commits or code. No Fable. Haiku subagents for searches if useful.

Keep context lean (grep then read line ranges; never whole files over 300 lines). Stop when every row is done or your context passes about 150k: commit, stop the server, then hand back one five-line report: status; rows closed (ids, hashes); rows left (ids); not verified; new LEDGER ids.
