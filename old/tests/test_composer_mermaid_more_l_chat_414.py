"""Kanban, XY chart, quadrant and sequence diagrams from the notebook, with no model (L-chat-414).

The owner, 2026-12-07: "the ask, chat and agent need to be able to answer to and comply to absolutely every exact
and detailed and specific request". "Make a kanban of my tasks", "chart my runs by week", "a quadrant of my projects
by effort and value" and "a sequence diagram of the login steps in my note" each give that diagram, built from the
notes, or one honest line saying why not. Every source here was rendered by the vendored Mermaid 12.2.0 in the app
with no parse error (the sweep is named in CHANGELOG)."""

from __future__ import annotations

import json
import re

import pytest

from tessellate.ai import composer_mermaid_more as more
from tessellate.ai import composer_mermaid_more_kinds as kinds


def _note(i: int, content: str, day: str = "2026-07-01", title: str = "", tags: tuple = ()) -> dict:
    return {"id": i, "title": title, "content": content, "tags": list(tags), "created_at": f"{day}T09:00:00"}


def _fence(text: str) -> str:
    found = re.search(r"```mermaid\n(.*?)\n```", text, re.S)
    assert found, text
    return found.group(1)


# --- what is asked ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("question", "kind"),
    [
        ("make a kanban of my tasks", "kanban"),
        ("Make a kanban board of my tasks", "kanban"),
        ("show my tasks as a kanban board", "kanban"),
        ("a kanban of my garden jobs", "kanban"),
        ("chart my runs by week", "xychart"),
        ("plot my spending by month", "xychart"),
        ("make a line chart of my weight per week", "xychart"),
        ("a quadrant of my projects by effort and value", "quadrant"),
        ("draw a quadrant chart of my ideas by impact and effort", "quadrant"),
        ("a priority matrix of my projects", "quadrant"),
        ("a sequence diagram of the login steps in my note", "sequence"),
        ("turn my login note into a sequence diagram", "sequence"),
    ],
)
def test_the_kind_asked_for_is_read(question, kind):
    assert more.asks(question) == kind


@pytest.mark.parametrize(
    "question",
    [
        "what is a kanban",
        "how do sequence diagrams work",
        "chart my notes by month",
        "chart my notes per tag",
        "how many runs this week",
        "make a flowchart of my move",
        "notes about the quadrant in the garden",
        "chart my runs",
    ],
)
def test_other_asks_are_not_read(question):
    assert more.asks(question) is None


# --- kanban ---------------------------------------------------------------------------------


def test_a_kanban_of_my_tasks_puts_each_box_in_its_column():
    notes = [
        _note(1, "# Garden jobs\n- [ ] Buy compost\n- [x] Sow beans\n- [ ] Fix the gate (in progress)"),
        _note(2, "Shopping\n- [ ] Milk\n- [X] Bread"),
        _note(3, "A note with no boxes at all."),
    ]
    reply = more.answer("make a kanban of my tasks", notes)
    source = _fence(reply["text"])
    lines = source.splitlines()
    assert lines[0] == "kanban"
    columns = [line.strip() for line in lines if re.match(r"^  \S", line)]
    assert columns == ['c1["To do"]', 'c2["Doing"]', 'c3["Done"]']
    assert '"Buy compost"' in source and '"Milk"' in source and '"Fix the gate"' in source
    done = source.split('c3["Done"]')[1]
    assert '"Sow beans"' in done and '"Bread"' in done and "Milk" not in done
    assert reply["text"].startswith("Here are your 5 tasks from 2 notes as a kanban board")
    assert "2 to do, 1 doing, 2 done" in reply["text"]


def test_a_kanban_note_with_column_headings_keeps_its_columns():
    notes = [_note(1, "# Board\n## To do\n- Write the brief\n- Book the room\n## Doing\n- Draft the slides\n## Done\n- Pick a date")]
    source = _fence(more.answer("make a kanban of my tasks", notes)["text"])
    assert source.split('c2["Doing"]')[1].split("c3")[0].count("Draft the slides") == 1
    assert "Pick a date" in source.split('c3["Done"]')[1]


def test_a_kanban_on_a_subject_reads_only_its_notes():
    notes = [_note(1, "Garden\n- [ ] Weed the beds"), _note(2, "Work\n- [ ] Send the invoice")]
    source = _fence(more.answer("a kanban of my garden jobs", notes)["text"])
    assert "Weed the beds" in source and "invoice" not in source


def test_a_kanban_with_no_tasks_says_why_in_one_line():
    reply = more.answer("make a kanban of my tasks", [_note(1, "Just a thought about tea.")])
    assert "```" not in reply["text"] and "\n" not in reply["text"]
    assert "no checklist" in reply["text"].lower()


def test_a_long_column_is_capped_with_a_count():
    notes = [_note(1, "\n".join(f"- [ ] Task {n}" for n in range(1, 21)))]
    source = _fence(more.answer("make a kanban of my tasks", notes)["text"])
    assert source.count("Task ") == kinds.MAX_CARDS - 1 and "and 13 more" in source


# --- XY chart --------------------------------------------------------------------------------


RUNS = [
    _note(1, "Ran 5 km along the river.", "2026-07-06", tags=("running",)),
    _note(2, "Morning run, 8 km, felt strong.", "2026-07-08"),
    _note(3, "Long run today: 10 km.", "2026-07-21"),
    _note(4, "Bought new trainers for 60 pounds.", "2026-07-09"),
]


def test_runs_by_week_sum_the_distance_each_week_with_empty_weeks_kept():
    reply = more.answer("chart my runs by week", RUNS)
    source = _fence(reply["text"])
    assert source.splitlines()[0] == "xychart"
    assert 'x-axis ["6 Jul", "13 Jul", "20 Jul"]' in source
    assert "bar [13, 0, 10]" in source
    assert 'y-axis "km" 0 -->' in source
    assert "3 notes on runs" in reply["text"] and "km" in reply["text"]


def test_dated_lines_in_one_log_note_are_each_a_point():
    log = _note(1, "# Run log\n- 2026-07-06: 5 km\n- 2026-07-07: 3 km\n- 2026-07-15: 6 km", "2026-07-20")
    source = _fence(more.answer("chart my runs by week", [log])["text"])
    assert "bar [8, 6]" in source


def test_a_line_chart_by_month_when_asked():
    notes = [_note(1, "Spent £40 on food", "2026-05-03", title="Spending"), _note(2, "Spending: £25 on books", "2026-07-11")]
    source = _fence(more.answer("make a line chart of my spending by month", notes)["text"])
    assert 'x-axis ["May", "Jun", "Jul"]' in source and "line [40, 0, 25]" in source


def test_runs_with_no_measure_are_counted_and_the_line_says_so():
    notes = [_note(1, "Went for a run.", "2026-07-06"), _note(2, "Another run by the canal.", "2026-07-07")]
    reply = more.answer("chart my runs by week", notes)
    assert "bar [2]" in _fence(reply["text"])
    assert "counts" in reply["text"].split("\n")[0]


def test_a_chart_with_no_notes_on_the_subject_says_why():
    reply = more.answer("chart my swims by week", RUNS)
    assert "```" not in reply["text"] and "swims" in reply["text"]


# --- quadrant --------------------------------------------------------------------------------


PROJECTS = [
    _note(1, "Website redo project. Effort: 2/5. Value: 4/5", title="Website redo"),
    _note(2, "Shed project: effort high, value low", title="Shed"),
    _note(3, "# Side projects\n- Garden app: effort 8, value 9\n- Recipe book: effort 3, value 2"),
    _note(4, "A project with no scores yet", title="Boat"),
]


def _points(source: str) -> dict[str, tuple[float, float]]:
    return {m.group(1): (float(m.group(2)), float(m.group(3))) for m in re.finditer(r'^  "([^"]+)": \[([\d.]+), ([\d.]+)\]$', source, re.M)}


def test_a_quadrant_of_projects_places_each_by_its_two_scores():
    reply = more.answer("a quadrant of my projects by effort and value", PROJECTS)
    source = _fence(reply["text"])
    assert source.splitlines()[0] == "quadrantChart"
    assert 'x-axis "Low effort" --> "High effort"' in source and 'y-axis "Low value" --> "High value"' in source
    points = _points(source)
    assert set(points) == {"Website redo", "Shed", "Garden app", "Recipe book"}
    assert points["Website redo"][0] < 0.5 < points["Website redo"][1]
    assert points["Shed"][0] > 0.5 > points["Shed"][1]
    assert points["Garden app"][0] > 0.5 and points["Garden app"][1] > 0.5
    assert "Boat" in reply["text"]  # the one left out is named


def test_a_quadrant_with_no_scores_says_what_it_looked_for():
    reply = more.answer("a quadrant of my projects by effort and value", [_note(1, "My boat project", title="Boat")])
    assert "```" not in reply["text"] and "effort" in reply["text"] and "value" in reply["text"]


# --- sequence --------------------------------------------------------------------------------


LOGIN = _note(
    7,
    "# Login steps\n1. The user enters their email and password\n2. The app sends them to the server\n"
    "3. The server checks the password\n4. The server returns a token to the app\n5. The app shows the home page",
)


def _messages(source: str) -> list[tuple[str, str, str]]:
    return [(m.group(1), m.group(2), m.group(3)) for m in re.finditer(r"^  (p\d+)-{1,2}>>(p\d+): (.*)$", source, re.M)]


def test_a_sequence_of_the_login_steps_has_an_actor_each_and_a_message_a_step():
    reply = more.answer("a sequence diagram of the login steps in my note", [_note(1, "Bread recipe: flour, water"), LOGIN])
    source = _fence(reply["text"])
    assert source.splitlines()[0] == "sequenceDiagram"
    names = dict(re.findall(r"^  participant (p\d+) as (.*)$", source, re.M))
    assert list(names.values()) == ["The user", "The app", "The server"]
    sent = _messages(source)
    assert [(names[a], names[b]) for a, b, _t in sent] == [
        ("The user", "The app"), ("The app", "The server"), ("The server", "The server"), ("The server", "The app"), ("The app", "The user"),
    ]
    assert sent[0][2] == "Enters their email and password"
    assert "-->>" in source.splitlines()[-2]  # "returns" is a reply
    assert "Login steps" in reply["text"]


def test_a_dialogue_note_is_a_sequence_between_its_speakers():
    talk = _note(1, "Call with the bank\nMe: I want to close my account\nBank: Which account?\nMe: The savings one")
    source = _fence(more.answer("make a sequence diagram of my call with the bank", [talk])["text"])
    names = dict(re.findall(r"^  participant (p\d+) as (.*)$", source, re.M))
    assert [(names[a], names[b], t) for a, b, t in _messages(source)][0] == ("Me", "Bank", "I want to close my account")


def test_a_note_with_one_actor_says_why_not():
    alone = _note(1, "# Login steps\n1. Open the laptop\n2. Type the password\n3. Press enter")
    reply = more.answer("a sequence diagram of the login steps in my note", [alone])
    assert "```" not in reply["text"] and "\n" not in reply["text"] and "one" in reply["text"]


def test_no_note_on_the_subject_says_so():
    reply = more.answer("a sequence diagram of the login steps in my note", [_note(1, "Bread recipe")])
    assert "```" not in reply["text"] and "login" in reply["text"]


# --- safe by construction --------------------------------------------------------------------


AWKWARD = 'He said "go" #1; <b>x</b> [link](http://a) {a} [b] `c` --> d : e %% f'


def test_awkward_words_cannot_break_a_line():
    board = kinds.kanban([("To do", [AWKWARD])])
    chart = kinds.xychart(AWKWARD, AWKWARD, [AWKWARD, "b"], [1, 2], line=False)
    matrix = kinds.quadrant(AWKWARD, AWKWARD, AWKWARD, [(AWKWARD, 0.2, 0.7)])
    seq = kinds.sequence([AWKWARD, "B"], [(0, 1, AWKWARD, False)])
    for source in (board, chart, matrix, seq):
        for line in source.splitlines()[1:]:
            assert "%%" not in line and "<" not in line and "#" not in line and ";" not in line and "`" not in line
            assert line.count('"') % 2 == 0
    assert "-->" not in matrix.split("x-axis")[0] and matrix.count("-->") == 2
    assert all(line.count(":") == 1 for line in seq.splitlines() if ">>" in line)


# --- the chat ----------------------------------------------------------------------------------


def _answer(client, question: str) -> str:
    response = client.post("/chat/stream", json={"question": question})
    events = [json.loads(line) for line in response.text.splitlines() if line.strip()]
    return "".join(e.get("delta", "") for e in events if e.get("type") == "answer")


@pytest.fixture
def notebook(ai_client, fake_ollama):
    fake_ollama.running = False
    for content in (
        "# Garden jobs\n- [ ] Buy compost\n- [x] Sow beans",
        "# Run log\n- 2026-07-06: 5 km\n- 2026-07-08: 8 km\n- 2026-07-21: 10 km",
        "# Projects\n- Website redo: effort 2/5, value 4/5\n- Shed: effort 4/5, value 1/5",
        LOGIN["content"],
    ):
        ai_client.post("/entries", json={"content": content})
    return ai_client


@pytest.mark.parametrize(
    ("question", "header"),
    [
        ("make a kanban of my tasks", "kanban"),
        ("chart my runs by week", "xychart"),
        ("a quadrant of my projects by effort and value", "quadrantChart"),
        ("a sequence diagram of the login steps in my note", "sequenceDiagram"),
    ],
)
def test_chat_draws_each_from_the_notebook(notebook, question, header):
    said = _answer(notebook, question)
    assert said.startswith("Here ") and "without a model" in said
    assert _fence(said).splitlines()[0] == header


def test_chat_says_why_when_there_is_nothing_to_draw(ai_client, fake_ollama):
    fake_ollama.running = False
    ai_client.post("/entries", json={"content": "A thought about tea."})
    said = _answer(ai_client, "make a kanban of my tasks")
    assert "```" not in said and "checklist" in said


@pytest.mark.parametrize(
    "question",
    ["make a kanban of my tasks", "chart my runs by week", "a quadrant of my projects by effort and value", "a sequence diagram of my run project"],
)
def test_a_50k_adversarial_note_is_read_quickly(question):
    hostile = _note(1, "run project effort" + " \t" * 12_000 + "- [ ] x" + "effort " * 3000 + "A:" + " " * 8000 + "->" * 2000)
    # A pattern that backtracks on this note never returns; returning at all is the check, and the
    # answer's own shape is what the neighbouring tests pin.
    more.answer(question, [hostile] * 3)
