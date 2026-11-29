"""Source text: a workflow runs only on GitHub's runners, so its pins are read from the YAML.

A third-party action in a workflow that can write is pinned to a commit
(dependabot #275): a tag can be moved to other code; a SHA cannot. The tag
stays in a comment so dependabot keeps the pin current."""

from __future__ import annotations

import re
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
USES = re.compile(r"uses:\s*([\w.-]+/[\w./-]+)@(\S+)(.*)")


def test_write_scoped_workflows_pin_third_party_actions_to_a_sha():
    loose = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        if not re.search(r"^\s+[\w-]+:\s*write\b", text, re.M):
            continue
        for action, ref, rest in USES.findall(text):
            if action.startswith("actions/"):
                continue  # GitHub's own
            if not re.fullmatch(r"[0-9a-f]{40}", ref) or "#" not in rest:
                loose.append(f"{path.name}: {action}@{ref}")
    assert not loose, loose
