"""Source text: the previews, the record block and the arrow are drawn by the page, which has no DOM here; the rest runs.

Seven faults of the Ask tab seen on 2026-12-24: raw markdown in item previews, a UTC day in the record block,
a right-aligned word count, a lower-case opening that called a document a note, weak documents counted as being
about a subject, "write" read as a topic, a grey strip beside a sketch and the back-to-top arrow over an answer."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_digest_members, composer_frame, composer_read
from tessellate.api import chat_items, chat_layout
from tessellate.core import deps
from tessellate.entry import manager
from tessellate.repo import documents
from tests._app_js import frontend_text

#: 07:00 on 17 July in Sydney, stored as the UTC day before.
EARLY = datetime(2026, 7, 16, 21, 0)


@pytest.fixture()
def sydney(client):
    deps.get_config().set_preference("timezone", "Australia/Sydney")


def test_item_and_source_previews_are_plain_words():
    assert "plainText(entry.content" in frontend_text("answer-cite.js").split("function itemResult")[1].split("\n  }")[0]
    assert "plainText(text)" in frontend_text("answer-kit.js").split("const preview = (text) =>")[1].split("};")[0]


def test_the_record_block_says_the_persons_day(session, sydney):
    entry = manager.create_entry(session, "# Kettle\n\nDescaled it with vinegar.")
    entry.created_at = EARLY
    session.commit()
    block = chat_layout._record(session, {"notes": [{"id": entry.id}]})  # noqa: SLF001
    assert block["fields"][0] == {"label": "Written", "value": "17 July 2026"}
    other = manager.create_entry(session, "# Toaster\n\nNew crumb tray.")
    other.created_at = EARLY
    session.commit()
    both = {"notes": [{"id": entry.id}, {"id": other.id}]}
    assert [i["at"] for i in chat_layout._timeline(session, both)["items"]] == ["2026-07-17"] * 2  # noqa: SLF001
    assert "17 July 2026" in chat_layout._cards_of(session, [entry.id, other.id])["items"][0]["meta"]  # noqa: SLF001


def test_a_document_card_carries_the_instant_it_was_written(session):
    doc = documents.create(session, title="Kettle manual", content="Fill it first.", file_type="md")
    doc.created_at = EARLY
    session.commit()
    row = chat_items._row(("document", "documents", doc.id), {"title": doc.title, "body": doc.content, "written": "2026-07-16"})  # noqa: SLF001
    assert chat_items.timed(session, [row])[0].created_at.isoformat() == "2026-07-16T21:00:00+00:00"


def test_a_records_word_count_is_aligned_like_the_other_values():
    assert "is-num" not in frontend_text("reply-layout.js").split("function recordBody")[1].split("\n  }")[0]


@pytest.mark.parametrize("kind, noun", [("note", "note"), ("document", "document"), ("code", "code file")])
def test_a_lower_case_name_says_what_it_is(kind, noun):
    note = {"id": 1, "kind": kind, "content": "# test-plan\n\nIt has two parts."}
    assert composer_frame.name_of(note) == f"your test-plan {noun}"


def test_a_sentence_opening_on_the_name_starts_with_a_capital():
    view = composer_read.read_note({"id": 1, "kind": "document", "content": "# test-plan\n\n## One\n\nA.\n\n## Two\n\nB."}, 0)
    said = composer_digest_members.with_antecedent("it has two sections", view, [], composer_frame._lower)  # noqa: SLF001
    assert said.startswith("[**Your test-plan document**](") and said.endswith(" has two sections")


def _views(*notes):
    return [composer_read.read_note({"id": i, "kind": k, "content": c}, i) for i, (k, c) in enumerate(notes, 1)]


FILLER = " ".join(f"Step {n} checks the next screen." for n in range(20))


def test_a_document_that_only_mentions_the_subject_is_not_counted_beside_a_note():
    views = _views(("note", "Bought a trackball for the study."),
                   ("document", f"# Release checklist\n\n{FILLER} Try the trackball once."),
                   ("document", "# Trackball setup\n\nPlug it in."))
    found = composer_digest_members._members("what did I write about the trackball?", views)  # noqa: SLF001
    assert sorted(v.id for v in found) == [1, 3]


def test_a_document_is_still_read_when_nothing_else_mentions_the_subject():
    views = _views(("document", f"# Release checklist\n\n{FILLER} Try the trackball once."))
    assert [v.id for v in composer_digest_members._members("what did I write about the trackball?", views)] == [1]  # noqa: SLF001


@pytest.mark.parametrize("said", ["what did I write about the kettle", "what I wrote about the kettle"])
def test_write_is_not_a_topic(said):
    assert composer_frame.topic_words(said) == "kettle"


def test_writing_is_still_a_topic():
    assert composer_frame.topic_words("what did I write about my writing course") == "writing course"


def test_a_cards_picture_box_is_the_pictures_own_shape():
    from pathlib import Path

    css = (Path(__file__).resolve().parents[1] / "frontend/css/reply-kit-lazy.css").read_text(encoding="utf-8")
    rule = css.split("li.record-card > .entry-row-thumb {")[1].split("}")[0]
    assert "inline-size: auto" in rule and "max-block-size" in rule and "background" not in rule


def test_ask_keeps_a_gutter_for_the_back_to_top_arrow():
    from pathlib import Path

    css = (Path(__file__).resolve().parents[1] / "frontend/css/04-chat-dock-appearance.css").read_text(encoding="utf-8")
    assert "padding-inline-end: calc(var(--scroll-top-clearance)" in css.split("#tab-notes #ask {")[1].split("}")[0]
