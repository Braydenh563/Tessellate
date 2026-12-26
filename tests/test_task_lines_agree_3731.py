"""Source text: that no other module spells the box of a task line cannot be seen by running one (L-general-3731).

One shape of a task line: every reader of `- [ ]` answers as the shared fixture says.

About sixty regexes each had their own shape, so a numbered task was a task to the Tasks list and not to the chat.
"""

from __future__ import annotations

import importlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((Path(__file__).parent / "fixtures" / "task_lines.json").read_text(encoding="utf-8"))["cases"]

#: (module, the pattern's name, which lines it is for): "any" box, "open", "done"; "named" variants need words.
READERS = [
    ("core.note_marks", "TASK_LINE", "any"),
    ("ai.line_kind", "OPEN_TASK_LINE", "open"),
    ("ai.study", "BOX", "any"),
    ("ai.study", "_CHECK", "any-named"),
    ("ai.ask_shape", "_TASK", "any-named"),
    ("ai.activity", "_CHECK_ITEM", "any-named"),
    ("ai.composer_items", "_CHECK", "any-named"),
    ("ai.composer_mermaid", "_TASK", "any-named"),
    ("ai.composer_mermaid_more", "_BOX", "any-named"),
    ("ai.notebook_filters", "_BOX", "any"),
    ("ai.follow_items", "_BOX_LINE", "any-named"),
    ("ai.parity_acts", "_OPEN_ITEM", "open-named"),
    ("ai.slash_more", "_OPEN_BOX", "open-named"),
    ("ai.composer_slots", "_OPEN_BOX", "open-named"),
    ("ai.task_acts", "_BOX", "open-named"),
    ("ai.task_acts", "_TICKED", "done-named"),
    ("ai.composer_plan", "_DONE", "done"),
    ("entry.task_lines", "_BOX", "any"),
    ("api.routes_entities", "_TASK", "any"),
    ("api.chat_cited", "_CHECKLIST", "any"),
    ("api.entry_out", "_TASK_DONE", "done"),
    ("api.entry_out", "_TASK_OPEN", "open"),
    ("ai.personal_pairs", "_TO_DO", "open"),
]


#: How many box patterns each file still spells: marks taken off or swapped in a line already chosen, never the
#: choosing. A count only goes down; a new reader goes through core/task_line.py or mdList (markdown.js).
SPELLED = {
    "act_steps.py": 1, "ask_item.py": 1, "ask_shape.py": 1, "composer_assign.py": 1, "composer_chat.py": 1, "composer_concise.py": 1,
    "composer_edit.py": 1, "composer_frame.py": 2, "composer_graph.py": 1, "composer_judge.py": 1, "composer_lists.py": 1, "composer_mermaid.py": 2,
    "composer_notes.py": 2, "composer_plan.py": 1, "composer_read.py": 2, "composer_read_next.py": 2, "composer_reading.py": 1, "composer_slots.py": 1,
    "composer_study.py": 1, "composer_tidy.py": 1, "composer_turn_frame.py": 1, "composer_write.py": 1, "day_digest.py": 1, "factgraph.py": 1,
    "insights.py": 1, "kept_numbers.py": 2, "no_model_text.py": 1, "parity_acts.py": 1, "promises_read.py": 2, "study.py": 2, "task_acts.py": 4,
    "tool_say_links.py": 1, "chat_service_walk.py": 1, "library_clip.py": 1, "routes_documents.py": 1,
    "wb_import.py": 1, "cjk.py": 1, "note_marks.py": 1, "link_wording.py": 1, "manager_text.py": 1, "meetings.py": 1, "private_words.py": 1,
    "task_import.py": 1, "answer-cite.js": 1, "capture-card.js": 1, "chat-attach.js": 1, "dashboard-cards.js": 1, "documents-cm-load.js": 1,
    "documents-cm-widgets.js": 1, "documents-cm.js": 2, "documents-instruments.js": 1, "documents-md-actions.js": 1, "documents-prose-fill.js": 2,
    "documents-prose-suggest.js": 1, "documents-prose.js": 3, "documents-view.js": 1, "editor-boot.js": 1, "entry-card.js": 2, "list-kit.js": 1,
    "markdown.js": 3, "meetings-wrap.js": 1, "notes-list.js": 1, "read-tasks.js": 4, "shell-reminders.js": 1,
    #: Both take every opening mark (heading, quote, bullet, box, "[]" too) off words already in hand, to quote or
    #: to judge a name by; neither asks whether the line is a task.
    "matched.py": 1, "mention.js": 1,
}


@pytest.mark.parametrize(("module", "name", "kind"), READERS, ids=[f"{m}.{n}" for m, n, _ in READERS])
def test_every_reader_answers_as_the_fixture_does(module: str, name: str, kind: str) -> None:
    pattern = getattr(importlib.import_module(f"tessellate.{module}"), name)
    state, _, named = kind.partition("-")
    wrong = []
    for case in CASES:
        mark = case["mark"]
        wanted = mark is not None and (state == "any" or (mark == " ") == (state == "open")) and (not named or bool(case["words"]))
        if bool(pattern.search(case["line"])) is not wanted:
            wrong.append(f"{case['line']!r}: {'missed' if wanted else 'read as a task'}")
    assert not wrong, "; ".join(wrong)


def test_the_one_reader_takes_a_line_apart() -> None:
    from tessellate.core import task_line

    for case in CASES:
        found = task_line.read(case["line"])
        assert (found[2], found[3]) == (case["mark"], case["words"]) if case["mark"] else found is None, case["line"]


def test_the_page_reads_the_same_lines() -> None:
    """The page's `mdList.task`, run by node on the same fixture."""
    markdown = (ROOT / "frontend" / "js" / "markdown.js").read_text(encoding="utf-8")
    block = markdown.split("// MD-LISTS-BEGIN")[1].split("// MD-LISTS-END")[0]
    script = f"{block}\nconst cases = {json.dumps(CASES)};\nconsole.log(JSON.stringify(cases.map((c) => mdList.task(c.line)?.slice(1) ?? null)));"
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    said = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout)
    for case, got in zip(CASES, said, strict=True):
        assert got == ([case["mark"], case["words"]] if case["mark"] else None), case["line"]


def test_no_new_shape_of_a_task_line_is_written_elsewhere() -> None:
    """A box literal anywhere in a line of code, inline or named, in Python or the page."""
    box = re.compile(r"\\\[(?:\\s\*)?(?:\((?:\?P<\w+>)?)?(?:\[(?: |\\t)?[xX]{1,2} ?\]\??|\[ \\t\]| |\[xX \]|\[ x\])\)?(?:\\s\*)?\\\]")
    found: dict[str, int] = {}
    for folder, kind in (("src/tessellate", "*.py"), ("frontend/js", "*.js")):
        for path in sorted((ROOT / folder).rglob(kind)):
            lines = path.read_text(encoding="utf-8").split("\n")
            count = sum(len(box.findall(line)) for line in lines if not line.lstrip().startswith(("#", "//")))
            if count and path.name != "task_line.py":
                found[path.name] = count
    grown = {name: (count, SPELLED.get(name, 0)) for name, count in found.items() if count > SPELLED.get(name, 0)}
    assert not grown, f"a new task-line pattern (now, allowed): {grown}"
    stale = {name: (found.get(name, 0), count) for name, count in SPELLED.items() if found.get(name, 0) < count}
    assert not stale, f"lower the count in SPELLED (now, listed): {stale}"


@pytest.mark.parametrize("line", ["- [ ]   milk  #p/high\r", "a. [ ] milk\r", "- [ ] [link](u)"])
def test_a_tick_changes_only_the_box(line: str) -> None:
    from tessellate.entry import task_lines

    text = f"Shop\r\n{line}\nafter"
    words = task_lines.parse(text)[0]["text"]
    ticked = task_lines.tick(text, 1, words, True)
    assert ticked == text.replace("[ ]", "[x]", 1)
    assert task_lines.tick(ticked, 1, words, False) == text
