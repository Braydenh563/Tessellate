"""Documents searched by meaning, in sections (L-chat-837): stored beside the notes' vectors, by one pipeline."""

from __future__ import annotations

import subprocess

import pytest
from sqlalchemy import select, update

from tessellate.ai import embeddings, embeddings_documents
from tessellate.core import crypto, deps, vault
from tessellate.core.database import Document, DocumentVector
from tessellate.search import document_rows, document_vectors
from tests._clock import SUITE_NOW, pin_clock
from tests._meaning_fake import MeaningEmbeddings

FILLER = "Plain words about nothing in particular that say very little to anyone who happens to read them here."
HANDBOOK = (
    f"# Handbook\n\n{FILLER}\n\n## Evenings\n\nThe putter and the driver stay in the hall cupboard, and the full "
    f"eighteen holes take us until it gets dark on most evenings.\n\n## Closing\n\n{FILLER}\n"
)


@pytest.fixture()
def fake(app_state, monkeypatch):
    """The pass a save asks for is held back: each test runs its own, and on a slow machine the real one came first."""
    monkeypatch.setattr(embeddings_documents, "QUIET", 3600.0)
    made = MeaningEmbeddings()
    deps.override_ai(embeddings=made)
    return made


@pytest.fixture()
def unlocked():
    vault.set_key(crypto.new_dek())
    yield
    vault.close()


def _made(session, content=HANDBOOK, title="Club papers", **more) -> Document:
    document = Document(title=title, content=content, **more)
    session.add(document)
    session.commit()
    return document


def _pass(service) -> int:
    return embeddings_documents.embed_owed(service, deps.get_db().session)


def _rows(session, document_id: int) -> list[DocumentVector]:
    session.expire_all()
    return list(session.scalars(select(DocumentVector).where(DocumentVector.document_id == document_id).order_by(DocumentVector.ordinal)))


def _find(client, q: str) -> list[dict]:
    return [h for h in client.get("/search", params={"q": q, "limit": 20}).json()["hits"] if h["kind"] == "document"]


def test_a_document_is_cut_at_its_headings():
    from tessellate.ai.chunks import section_chunks

    cut = [HANDBOOK[a:b] for a, b in section_chunks(HANDBOOK)]
    assert [piece.splitlines()[0] for piece in cut] == ["# Handbook", "## Evenings", "## Closing"]
    long = "\n\n".join(FILLER for _ in range(60))
    pieces = section_chunks(long)
    assert 5 <= len(pieces) <= 12 and all(b > a for a, b in pieces)
    fenced = "# One\n\n```\n# not a heading\n```\n\n" + FILLER
    assert len(section_chunks(fenced)) == 1


def test_the_startup_pass_covers_documents_already_there(fake, session):
    document = _made(session)
    embeddings.backfill_missing(fake, deps.get_db().session)
    rows = _rows(session, document.id)
    assert [r.ordinal for r in rows] == [0, 1, 2] and not any(r.stale for r in rows)
    assert all(r.model_version == fake.backend_id() for r in rows)
    assert _pass(fake) == 0, "nothing owed is nothing done"


def test_code_diagrams_and_private_documents_are_not_embedded(fake, session, unlocked):
    kept = [_made(session, "x = golf()\n" * 30, "a.py", file_type="py"), _made(session, "graph TD; golf-->uni", "d", file_type="mmd"),
            _made(session, is_private=True), _made(session, "", "")]
    _pass(fake)
    assert [len(_rows(session, d.id)) for d in kept] == [0, 0, 0, 0]


def test_a_search_by_meaning_opens_the_document_at_the_section(fake, client, session):
    deps.override_ai(embeddings=fake)
    document = _made(session)
    _made(session, FILLER, "Other")
    assert not _find(client, "golf")
    _pass(fake)
    (hit,) = _find(client, "golf")
    assert hit["id"] == document.id
    assert hit["line"] == HANDBOOK[: HANDBOOK.index("## Evenings")].count("\n") + 1
    assert "putter" in hit["snippet"] and "similar meaning" in hit["explain"]


def test_an_edit_leaves_search_at_once_and_re_embeds_only_what_changed(fake, client, session, monkeypatch):
    deps.override_ai(embeddings=fake)
    document = _made(session)
    _pass(fake)
    assert _find(client, "golf")
    document.content = HANDBOOK.replace("The putter and the driver stay", "The milk and the eggs stay").replace("eighteen holes", "eighteen rounds")
    session.commit()
    assert not _find(client, "golf"), "a section of the old text still answered"
    asked: list[str] = []
    real = fake.embed_text
    monkeypatch.setattr(fake, "embed_text", lambda text: asked.append(text) or real(text))
    assert _pass(fake) == 1
    assert len(asked) == 1 and "milk" in asked[0]
    monkeypatch.undo()
    assert not _find(client, "golf") and _find(client, "rice")


def test_an_edit_during_the_embedding_stays_owed(fake, session, monkeypatch):
    document = _made(session)
    real = fake.embed_text

    def edit_meanwhile(text):  # noqa: ANN001, ANN202
        monkeypatch.setattr(fake, "embed_text", real)
        with deps.get_db().session() as other:
            other.get(Document, document.id).content = "# New\n\nmilk and eggs"
            other.commit()
        return real(text)

    monkeypatch.setattr(fake, "embed_text", edit_meanwhile)
    _pass(fake)
    rows = _rows(session, document.id)
    assert rows and not any(r.stale for r in rows)
    assert len(rows) == 1, "the rows left are the old text's"


def test_the_bin_hides_a_document_and_restore_brings_it_back(fake, client, session, monkeypatch):
    from tessellate.core.database import utcnow

    pin_clock(monkeypatch, SUITE_NOW)
    deps.override_ai(embeddings=fake)
    document = _made(session)
    _pass(fake)
    document.deleted_at = utcnow()
    session.commit()
    assert not _find(client, "golf")
    document.deleted_at = None
    session.commit()
    assert _find(client, "golf")
    from tessellate.entry import bin as entry_bin

    entry_bin.purge_document(session, document)
    session.commit()
    assert not _rows(session, document.id)


def test_a_document_made_private_loses_its_vectors_at_once(fake, client, session, unlocked):
    from tessellate.entry import private_space

    deps.override_ai(embeddings=fake)
    document = _made(session)
    _pass(fake)
    private_space.seal_document(session, document)
    session.commit()
    assert not _rows(session, document.id) and not _find(client, "golf")
    assert document.id not in document_vectors.nearest(session, fake.embed_text("golf"), fake.backend_id(), 0.0)
    _pass(fake)
    assert not _rows(session, document.id), "a private document was embedded"
    private_space.unseal_document(session, document)
    session.commit()
    _pass(fake)
    assert _rows(session, document.id)


def test_a_bulk_write_past_the_hook_never_shows_a_private_document(fake, client, session):
    deps.override_ai(embeddings=fake)
    document = _made(session)
    _pass(fake)
    session.execute(update(Document).where(Document.id == document.id).values(is_private=True))
    session.commit()
    embeddings.clean_orphaned_vectors(deps.get_db().session)
    assert not _rows(session, document.id)


def test_another_model_makes_every_document_owed(fake, session, monkeypatch):
    document = _made(session)
    _pass(fake)
    monkeypatch.setattr(type(fake), "backend_id", lambda self: "fake:other")
    assert document_rows.counts(session, "fake:other") == {"documents": 1, "documents_ready": 0}
    assert _pass(fake) == 1
    assert {r.model_version for r in _rows(session, document.id)} == {"fake:other"}


def test_stop_ends_the_pass_between_documents_and_the_next_one_resumes(fake, session, monkeypatch):
    from tessellate.core import jobruns

    documents = [_made(session, title=f"Paper {n}") for n in range(3)]
    real, seen = fake.embed_text, []

    def stop_after_one(text):  # noqa: ANN001, ANN202
        seen.append(text)
        jobruns.stop_asked.add("embeddings-backfill")
        return real(text)

    monkeypatch.setattr(fake, "embed_text", stop_after_one)
    embeddings.backfill_missing(fake, deps.get_db().session)
    assert sum(1 for d in documents if _rows(session, d.id)) == 1
    monkeypatch.setattr(fake, "embed_text", real)
    jobruns.stop_asked.discard("embeddings-backfill")
    embeddings.backfill_missing(fake, deps.get_db().session)
    assert all(_rows(session, d.id) for d in documents)


def test_settings_counts_the_documents_beside_the_notes(fake, client, session):
    deps.override_ai(embeddings=fake)
    _made(session)
    _made(session, "x = 1", "a.py", file_type="py")
    before = client.get("/search/stats").json()
    assert (before["documents"], before["documents_ready"]) == (1, 0)
    _pass(fake)
    after = client.get("/search/stats").json()
    assert (after["documents"], after["documents_ready"]) == (1, 1)


def test_a_save_is_embedded_in_the_background(fake, session, monkeypatch):
    monkeypatch.setattr(embeddings_documents, "QUIET", 0.0)
    document = _made(session)
    worker = embeddings_documents.worker()
    assert worker is not None, "the commit asked for no embedding"
    worker.join(10)
    assert _rows(session, document.id)


def test_ask_reads_and_cites_the_section(fake, client, session):
    from tessellate.api import chat_attach, chat_items, chat_pool, document_sources

    deps.override_ai(embeddings=fake)
    document = _made(session)
    for n in range(3):
        _made(session, FILLER, f"Other {n}")
    _pass(fake)
    (row,) = document_sources.by_meaning(session, "when do we play golf", set())
    assert row["id"] == document.id and row["kind"] == "document" and "putter" in row["content"]
    assert not document_sources.by_meaning(session, "when do we play golf", {("document", document.id)})
    line = HANDBOOK[: HANDBOOK.index("The putter")].count("\n") + 1
    composed = [{"kind": "document", "note_id": document.id, "start": row["content"].index("The putter"), "end": len(row["content"])}]
    chat_items.sourced(composed, [row])
    assert composed[0]["line"] == line
    for source in (row, chat_pool._document_row(document)):  # the sections, and a whole document the words found
        (said,) = chat_attach.grounded(session, "The putter and the driver stay in the hall cupboard. [1]", [source], None)
        assert (said["note_id"], said["line"]) == (document.id, line)


def test_the_read_tool_uses_the_stored_sections(fake, session, monkeypatch):
    from tessellate.ai.tools import documents as tool

    document = _made(session)
    _pass(fake)
    asked: list[str] = []
    real = fake.embed_text
    monkeypatch.setattr(fake, "embed_text", lambda text: asked.append(text) or real(text))
    said = tool._get_document(session, {"document_id": document.id, "query": "golf"})
    assert "putter" in said["content"] and asked == ["golf"]


def test_a_reindex_and_a_model_switch_read_the_documents_again(fake, session, monkeypatch):
    from tessellate.ai import model_manager
    from tessellate.core import jobruns

    document = _made(session)
    _pass(fake)
    asked = []
    monkeypatch.setitem(document_rows._above, "nudge", lambda: asked.append(1))
    model_manager._reindex_pass(deps.get_db(), fake, model_manager.Job(kind="reindex"), jobruns.Run("reindex", None))
    session.expire_all()
    assert asked and _rows(session, document.id) == []
    assert document_rows.owed(session, fake.backend_id()) == [document.id]


def test_settings_says_how_many_documents_are_read():
    from tests._app_js import frontend_text

    js = frontend_text("settings-health.js")
    line = js[js.index("function healthMeaningLine(") : js.index("// The jobs' typical")]
    said = subprocess.run(
        ["node", "-e", "const nounCount = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;\n" + line + """
        for (const stats of [{}, { vectors: 3, vectors_warm: true, documents: 4, documents_ready: 1 },
          { vectors: 0, documents: 1, documents_ready: 1 }]) console.log(healthMeaningLine(stats));"""],
        capture_output=True, text=True, check=True, timeout=30,
    ).stdout.splitlines()
    assert said == [
        "By words only: nothing is ready for search by meaning yet.",
        "3 items ready for search by meaning. 1 of 4 documents read so far.",
        "0 items ready for search by meaning. 1 document ready too, section by section.",
    ]
