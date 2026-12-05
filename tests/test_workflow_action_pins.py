"""Source text: a workflow runs only on GitHub's runners, so its pins are read from the YAML.

Every action in every workflow is pinned to a commit (dependabot #275,
L-general-2): a tag can be moved to other code; a SHA cannot. The tag stays in
a comment so dependabot keeps the pin current."""

from __future__ import annotations

import re
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
USES = re.compile(r"uses:\s*([\w.-]+/[\w./-]+)@(\S+)(.*)")


def test_every_action_in_every_workflow_is_pinned_to_a_sha():
    """Every `uses:` names a commit, GitHub's own actions and read-only
    workflows included (L-general-2): a moved tag runs new code in any job,
    and a read-only job still holds the checkout and the runner's secrets."""
    loose = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for action, ref, rest in USES.findall(path.read_text(encoding="utf-8")):
            if not re.fullmatch(r"[0-9a-f]{40}", ref) or not re.search(r"#\s*v\d", rest):
                loose.append(f"{path.name}: {action}@{ref}")
    assert not loose, loose


def test_every_checkout_drops_the_token_after_cloning():
    """No workflow pushes with the checkout's credentials, so none keeps them on
    disk for a later step to read (L-general-2). A job that must push says so here."""
    loose = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if "actions/checkout@" not in line:
                continue
            indent = len(line) - len(line.lstrip(" -"))
            block = []
            for nxt in lines[i + 1 :]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent and not nxt.lstrip().startswith("with"):
                    break
                block.append(nxt)
            if not any(b.strip() == "persist-credentials: false" for b in block):
                loose.append(f"{path.name}:{i + 1}")
    assert not loose, loose
