"""Filing with no model, per kind of note, through each kind's real entry point
(L-general-800, slice 1 of L-general-561's build order).

`tests/fixtures/filing/notes_kinds.json` is 60 hand-labelled notes, twelve per kind
(voice, ocr, clip, import, chat), one per category of `notes.json` in every kind.
They were written fresh, not copied from the seed notebook. Each kind goes in the
way a person's note does:

- voice: `routes_captions._save`, the live-captions note (a stamped heading, then the words)
- ocr: `capture.create` with `defer_filing`, as `POST /entries` does for text read off a picture
- clip: `POST /links/clip-page` (`routes_webclip`), the page's HTML through the extractor
- import: `POST /import/app?source=obsidian` (`entry/app_import.py`)
- chat: `ai/tools/tool_write._create_note` with no category, the model's create-note tool

The deferred ones are settled by the background pass itself
(`filing_background._file_entry_in_background`, run in line so the test is not racing
a thread); the seed notebook is the 120 notes of `notes.json`. No model, no embedder.

Recorded (right / not filed / notes): voice 9/3/12, ocr 9/3/12, clip 7/5/12, import 9/3/12
(0/12/12 before L-general-612 queued imports for filing), chat 8/4/12; all 42/18/60.

The test prints the per-kind top-1 table and asserts only that nothing is left
pending and that no note crosses into another space's categories. There is no
accuracy bar here: the per-kind bars are slice 4 of L-general-561.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tessellate.api import routes_captions
from tessellate.entry.schemas import EntryCreate
from tessellate.ai.tools import tool_write
from tessellate.core.database import Entry, impersonate_workspace
from tessellate.entry import capture, filing_background, manager

FIXTURES = Path(__file__).parent / "fixtures" / "filing"
SEED = json.loads((FIXTURES / "notes.json").read_text(encoding="utf-8"))
NOTES = json.loads((FIXTURES / "notes_kinds.json").read_text(encoding="utf-8"))
KINDS = ("voice", "ocr", "clip", "import", "chat")
CATEGORIES = {note["category"] for note in SEED}


def test_the_fixture_is_60_notes_twelve_per_kind_one_per_category() -> None:
    assert len(NOTES) == 60
    for kind in KINDS:
        assert sorted(n["category"] for n in NOTES if n["kind"] == kind) == sorted(CATEGORIES), kind
    assert len({n["content"] for n in NOTES}) == 60
    assert not {n["content"] for n in NOTES} & {n["content"] for n in SEED}, "the held-out notes are not in the seed"


@pytest.fixture()
def settled(client, session, monkeypatch):
    """Seed the notebook, hold back the background queue, return a filer that runs the pass in line."""
    monkeypatch.setattr(filing_background, "_queue_filing", lambda entry: None)
    for note in SEED:
        manager.create_entry(session, note["content"], category_name=note["category"])
    session.commit()
    return client


class _Captions:
    """The one thing `_save` reads off a live-captions session."""

    keep_audio = False

    def __init__(self, text: str) -> None:
        self._text = text

    def transcript(self) -> str:
        return self._text

    def discard_audio(self) -> None:
        pass


def _clip_html(note: dict) -> str:
    sentences = [s.strip() + "." for s in note["content"].split(". ") if s.strip()]
    paragraphs = ["<p>" + " ".join(sentences[i : i + 2]).replace("..", ".") + "</p>" for i in range(0, len(sentences), 2)]
    return f"<html><head><title>{note['title']}</title></head><body><article><h1>{note['title']}</h1>{''.join(paragraphs)}</article></body></html>"


def _make(kind: str, notes: list[dict], client, session) -> list[int]:
    """The notes of one kind through its entry point; the entry ids in order."""
    ids: list[int] = []
    if kind == "voice":
        for note in notes:
            ids.append(routes_captions._save(_Captions(note["content"]), session)["entry_id"])
    elif kind == "ocr":
        for note in notes:
            ids.append(capture.create(session, EntryCreate(content=note["content"], defer_filing=True)).entry.id)
    elif kind == "clip":
        for note in notes:
            sent = {"url": note["url"], "title": note["title"], "html": _clip_html(note)}
            reply = client.post("/links/clip-page", json=sent)
            assert reply.status_code == 201, reply.text
            ids.append(reply.json()["entry"]["id"])
    elif kind == "import":
        files = [("files", (f"vault/{n['file']}", n["content"].encode(), "text/markdown")) for n in notes]
        reply = client.post("/import/app?source=obsidian", files=files)
        assert reply.status_code == 201, reply.text
        by_path = {e.source_path: e.id for e in session.query(Entry).filter(Entry.source_path.isnot(None)).all()}
        ids = [by_path[f"obsidian:vault/{n['file']}"] for n in notes]
    else:
        for note in notes:
            ids.append(tool_write._create_note(session, {"content": note["content"]})["id"])
    return ids


def _file_pending(session, ids: list[int], space: str = "default") -> None:
    for entry_id in ids:
        filing_background._file_entry_in_background(entry_id, space)
    session.expire_all()


def _category_of(session, entry_id: int) -> str:
    return manager.category_name_for(session, session.get(Entry, entry_id))


def _imported_category(session, note: dict) -> str:
    entry = session.query(Entry).filter(Entry.source_path == f"obsidian:vault/{note['file']}").one()
    return manager.category_name_for(session, entry)


def test_per_kind_top1_through_each_entry_point(settled, session, capsys) -> None:
    table: dict[str, tuple[int, int, int]] = {}
    pending: list[tuple[str, int, str]] = []
    for kind in KINDS:
        notes = [n for n in NOTES if n["kind"] == kind]
        ids = _make(kind, notes, settled, session)
        _file_pending(session, ids)
        right = sum(_category_of(session, i) == n["category"] for i, n in zip(ids, notes))
        unfiled = sum(_category_of(session, i) == manager.UNCATEGORISED for i in ids)
        table[kind] = (right, unfiled, len(notes))
        pending += [(kind, i, state) for i in ids if (state := session.get(Entry, i).filing_state) in ("pending", manager.STAND_IN)]
    assert not pending, f"left pending after the background pass: {pending}"
    lines = ["", "filing with no model, top-1 per kind (right / not filed / notes):"]
    lines += [f"  {kind:<7}{table[kind][0]:>3} / {table[kind][1]:>2} / {table[kind][2]}  {table[kind][0] / table[kind][2]:.3f}" for kind in KINDS]
    total = sum(r for r, _u, _n in table.values())
    lines.append(f"  {'all':<7}{total:>3} / {sum(u for _r, u, _n in table.values()):>2} / 60  {total / 60:.3f}")
    with capsys.disabled():
        print("\n".join(lines))
    #: L-general-612: an import is filed like any deferred note (it recorded 0 / 12 before).
    assert table["import"][0] > 0, table["import"]
    imported = [n for n in NOTES if n["kind"] == "import"]
    reference = _make("ocr", imported, settled, session)
    _file_pending(session, reference)
    left = [
        n["file"]
        for n, ref in zip(imported, reference)
        if _category_of(session, ref) != manager.UNCATEGORISED and _imported_category(session, n) == manager.UNCATEGORISED
    ]
    assert not left, f"imported notes left Uncategorised where the words filer has an answer: {left}"


def test_no_note_is_filed_into_another_spaces_category(settled, session) -> None:
    """Two spaces with their own categories: the notes of every kind filed in Home never land in
    Garden's, and a note filed in Garden never lands in Home's."""
    reply = settled.post("/spaces", json={"name": "Garden"})
    assert reply.status_code == 200, reply.text
    garden = reply.json()["id"]
    garden_names = {"Allotment", "Greenhouse", "Pond"}
    with impersonate_workspace(session, garden):
        for name, text in (
            ("Allotment", "Dig the potato bed and plant the onion sets, tomatoes need a stake"),
            ("Allotment", "Allotment rota: water the beans, compost bin turned, slugs on the lettuce"),
            ("Greenhouse", "Greenhouse vents open by day, sow chilli seeds on the heated bench"),
            ("Pond", "Pond pump cleaned, frogspawn in the shallow end, net the leaves"),
        ):
            manager.create_entry(session, text, category_name=name)
        session.commit()
    for kind in KINDS:
        notes = [n for n in NOTES if n["kind"] == kind]
        ids = _make(kind, notes, settled, session)
        _file_pending(session, ids)
        names = {_category_of(session, i) for i in ids}
        assert not names & garden_names, (kind, names & garden_names)
    with impersonate_workspace(session, garden):
        made = [capture.create(session, EntryCreate(content=text, defer_filing=True)).entry.id for text in (
            "Plant the onion sets in the potato bed and stake the tomatoes",
            "Frogspawn in the pond, net the leaves and clean the pump",
            "Squats 5x5 and deadlifts at the gym, then a rowing machine 2k",
            "Lisbon trip hotel near the river, train to Porto",
        )]
        for entry_id in made:
            filing_background._file_entry_in_background(entry_id, garden)
        session.expire_all()
        names = {_category_of(session, i) for i in made}
    assert not names & CATEGORIES, names & CATEGORIES
    assert {manager.category_name_for(session, session.get(Entry, i)) for i in made[:2]} <= garden_names | {manager.UNCATEGORISED}


def test_a_200_note_import_is_queued_for_filing_in_the_cpu_budget(settled, session, monkeypatch) -> None:
    """L-general-612: the import queues every uncategorised note (the batch, one job each) and
    stays under 10 s of CPU; a note the source filed, and a private space's note, are not queued."""
    from tests._clock import cpu_time

    queued: list[int] = []
    monkeypatch.setattr(filing_background, "_queue_filing", lambda entry: queued.append(entry.id))
    words = [n["content"] for n in NOTES if n["kind"] == "import"]
    files = [("files", (f"vault/Folder{i % 7}/note{i}.md", f"{words[i % 12]} number {i}".encode(), "text/markdown")) for i in range(200)]
    with cpu_time() as cpu:
        reply = settled.post("/import/app?source=obsidian&folders=0", files=files)  # a folder files a note by itself (L-general-4632)
    assert reply.status_code == 201, reply.text
    assert cpu.took < 10, (cpu.took, cpu.why)
    assert len(queued) == 200
    assert {session.get(Entry, i).filing_state for i in queued} == {"pending"}


def test_a_note_the_source_filed_is_not_queued(settled, session, monkeypatch) -> None:
    queued: list[int] = []
    monkeypatch.setattr(filing_background, "_queue_filing", lambda entry: queued.append(entry.id))
    files = [("files", ("vault/a.md", b"---\ncategory: Gym\n---\nsquats today", "text/markdown")),
             ("files", ("vault/b.md", b"deploy and staging notes", "text/markdown"))]
    assert settled.post("/import/app?source=obsidian", files=files).status_code == 201
    assert len(queued) == 1
    assert session.get(Entry, queued[0]).source_path == "obsidian:vault/b.md"


def test_a_private_space_import_is_never_filed(settled, session, monkeypatch) -> None:
    queued: list[int] = []
    monkeypatch.setattr(filing_background, "_queue_filing", lambda entry: queued.append(entry.id))
    monkeypatch.setattr("tessellate.entry.private_space.is_private_space", lambda *_a, **_k: True)
    assert settled.post("/import/app?source=obsidian", files=[("files", ("vault/b.md", b"deploy and staging notes", "text/markdown"))]).status_code == 201
    assert queued == []
