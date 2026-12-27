"""What the review of the private drafts work found (2026-12-23): an ordinary draft lost on the way into a private
space, sealed drafts Settings did not count, a held edit sent from the wrong space, the desk window's plain draft, a
backup folder whose name ended the address, and Check and repair emptying a new notebook's old folder."""

from __future__ import annotations

import gzip
import os
import shutil
from contextlib import closing
from pathlib import Path

import pytest

from tessellate.core import backup_files, deps, selfcheck, undo_bin
from tessellate.entry import private_check
from tests._clock import SUITE_NOW, pin_clock
from tests.test_private_check_1222 import LONG, signed_in  # noqa: F401  # a fixture
from tests.test_private_space_files import _attach, _attachment_path
from tests.test_private_words_in_the_browser_3722 import JS_DIR, OUTBOX, WORDS, _page

node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
#: prefs.words itself, over the page's own stand-in for the rest of prefs.
_PREFS = (JS_DIR / "prefs.js").read_text(encoding="utf-8")
KEEP = "const words = (one, key, text, shut) => one.ctx.words.call(one.ctx.prefs, key, text, shut);"


def _words(tmp_path, script: str):
    start = _PREFS.index("  words(key, text, shut) {")
    body = _PREFS[start : _PREFS.index("\n  },", start)]
    name = tmp_path / "words.js"
    name.write_text("globalThis.words = function " + body.strip() + "\n};\n", encoding="utf-8")
    return _page(tmp_path, KEEP + script, *WORDS, str(name))


@node
def test_an_ordinary_draft_brought_into_a_private_space_stays_until_it_is_typed_on(tmp_path):
    assert _words(tmp_path, """
const one = page(); await rest(); words(one, "captureDraft", "shopping", false);
one.space = "shed"; one.fire("spacechange", { detail: { id: "shed", from: "home" } }); await rest();
words(one, "captureDraft", "shopping", true); await one.ctx.keepWords.settled();
const carried = [stored.get("captureDraft"), stored.has("sealedWords")];
words(one, "captureDraft", "shopping list", true); const during = stored.get("captureDraft"); await one.ctx.keepWords.settled();
say([carried, during, stored.has("captureDraft"), Object.keys(JSON.parse(stored.get("sealedWords")))])""") == [
        ["shopping", False], "shopping", False, ["captureDraft|space"]]


@node
@pytest.mark.parametrize("harm", ['one.ctx.heldFilesKeep.seal = async () => null;', "one.ctx.prefs.setJSON = () => true;", "one.noRoom = true;"], ids=["no key", "not written", "no room"])
def test_the_readable_copy_goes_only_once_the_sealed_one_is_there(tmp_path, harm):
    assert _words(tmp_path, """
const one = page(); await rest(); words(one, "captureDraft", "shopping", false);
""" + harm + """
words(one, "captureDraft", "shopping", true); await one.ctx.keepWords.settled();
say([stored.get("captureDraft") ?? null, stored.has("sealedWords")])""") == ["shopping", False]


@node
def test_a_seal_that_ends_in_the_next_space_leaves_what_is_typed_there(tmp_path):
    assert _words(tmp_path, """
const one = page(), go = (id, from) => { one.space = id; one.fire("spacechange", { detail: { id, from } }); };
await rest(); go("shed", "home"); await rest();
words(one, "captureDraft", "osprey nest", true); go("home", "shed"); words(one, "captureDraft", "shopping", false); await rest();
say([stored.get("captureDraft"), Object.keys(JSON.parse(stored.get("sealedWords")))])""") == ["shopping", ["captureDraft|space"]]


@node
def test_asking_for_a_private_spaces_password_is_not_a_lock(tmp_path):
    """The prompt is the lock screen's own card, so opening a shut private space threw the ordinary draft away."""
    assert _page(tmp_path, """
const one = page(); await rest(); const real = one.ctx.document.getElementById;
one.ctx.document.getElementById = (id) => (id === "lock-overlay" ? { classList: { contains: (name) => name === "lock-prompt" } } : real(id));
one.ctx.keepWords("captureDraft", "osprey nest", true); await one.ctx.keepWords.settled(); one.fire("lockscreen"); await rest();
say([one.ctx.heldFilesKeep.locked(), one.ctx.keepWords.read("captureDraft"), stored.has("sealedWords")])""", *WORDS) == [False, "osprey nest", True]
    wiring = (JS_DIR / "settings-wiring.js").read_text(encoding="utf-8")
    listener = wiring[wiring.index('document.addEventListener("lockscreen"') :][:220]
    assert ".lock-prompt" in listener and "prefs.remove(key)" in listener


@node
def test_a_held_edit_waits_for_the_private_space_its_note_is_in(tmp_path):
    assert _page(tmp_path, """
const one = page(); one.space = "shed"; one.fire("spacechange"); await rest(); one.gone = true;
await one.ctx.noteEditOutboxAdd(7, { content: "osprey nest", base_hash: "A" }, true);
one.gone = false; one.space = "home"; await one.ctx.flushNoteOutbox(); await rest(); const away = one.sent.length;
one.space = "shed"; await one.ctx.flushNoteOutbox(); await rest();
say([away, one.sent, stored.has("noteOutbox")])""", *OUTBOX) == [0, [["PUT", "/entries/7", "osprey nest", {"X-Workspace-ID": "shed", "X-Held-For": "*"}]], False]


@node
def test_settings_counts_a_sealed_draft_among_what_is_unsaved(tmp_path):
    kept = (JS_DIR / "browser-kept.js").read_text(encoding="utf-8")
    start = kept.index("  function draftsHeld() {")
    name = tmp_path / "held.js"
    names = kept[kept.index("  const DRAFTS = ") :].split("\n", 1)[0]
    name.write_text(names + "\n" + kept[start : kept.index("\n  }", start)] + "\n  }\nglobalThis.draftsHeld = draftsHeld;\n", encoding="utf-8")
    assert _page(tmp_path, """
const one = page(); await rest(); const none = one.ctx.draftsHeld();
one.ctx.keepWords("captureDraft", "osprey", true); one.ctx.keepWords("captureDraftTitle", "nest", true); await one.ctx.keepWords.settled();
const sealed = one.ctx.draftsHeld(); stored.set("captureCardDraft", "{}"); say([none, sealed, one.ctx.draftsHeld()])""", *WORDS, str(name)) == [0, 1, 2]


#: The desk's window: desk-env.js, no lock card, no Capture box; the server says which spaces there are.
_DESK = """
const desk = (spaces, prefs = {}) => { const one = page(), ctx = one.ctx; ctx.document.body = { dataset: { locked: "0" } };
  const real = ctx.document.getElementById; ctx.document.getElementById = (id) => (id === "lock-overlay" ? null : real(id));
  ctx.activeSpaceId = () => stored.get("spaceId") || "all"; ctx.spacesCache = spaces; ctx.prefsCache = prefs; return one; };
const asks = (one) => one.ctx.noteBoxPrivate(null, "captureCardPrivate");
"""


@node
def test_the_desk_window_knows_which_of_its_notes_will_be_private(tmp_path):
    env = (JS_DIR / "desk-env.js").read_text(encoding="utf-8")
    name = tmp_path / "env.js"
    name.write_text(env[env.index("window.noteBoxPrivate = ") :], encoding="utf-8")
    assert _page(tmp_path, _DESK + """
const all = [{ id: "home" }, { id: "shed", is_private: true }], seen = [asks(desk([])), asks(desk(all)), asks(desk(all, { new_notes_private: true }))];
stored.set("captureCardPrivate", "true"); seen.push(asks(desk(all))); stored.delete("captureCardPrivate");
stored.set("spaceId", "shed"); seen.push(asks(desk(all)));
const one = desk(all); one.space = "shed"; one.ctx.keepWords("captureCardDraft", "osprey nest", true); await one.ctx.keepWords.settled(); const open = atRest();
one.ctx.document.body.dataset.locked = "1"; one.fire("lockscreen");
say([seen, open.includes("osprey"), open.includes("captureCardDraft|"), one.ctx.keepWords.read("captureCardDraft") ?? null])""", str(name), *WORDS) == [
        [True, False, True, True, True], False, True, None]


def test_the_desk_window_loads_the_seal_before_the_card_and_says_what_is_private():
    """Source text: the script order and what the page's own request keeps, which no test drives without a browser."""
    desk = (JS_DIR / "desk-companion.js").read_text(encoding="utf-8")
    opens = desk[desk.index("async function openNoteCard()") :]
    assert opens.index("/js/kept-words.js") < opens.index('ensureModule("captureCard")')
    assert "new_notes_private: body.new_notes_private" in desk
    assert desk.index('new Event("lockscreen")') < desk.index("// --- the window")


@pytest.mark.parametrize("folder", ["a#b", "q?x", "50%25"])
def test_a_plain_backup_in_a_folder_of_any_name_is_read(signed_in, tmp_path, folder):  # noqa: F811
    note = signed_in.post("/entries", json={"content": LONG}).json()["id"]
    made = signed_in.post("/backups").json()["name"]
    signed_in.post(f"/entries/{note}/privacy", json={"private": True})
    moved = tmp_path / folder
    shutil.copytree(deps.get_config().data_dir / "backups", moved / "backups")
    copy = moved / "backups" / made
    if made.endswith(".gz"):  # a backup from before they were compressed: read where it is, not from a temporary copy
        copy.with_suffix("").write_bytes(gzip.decompress(copy.read_bytes()))
        copy.unlink()
    with closing(deps.get_db().session()) as session:
        assert private_check._readable_backups(session, moved) == [made.removesuffix(".gz")]


@pytest.fixture
def at_noon(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    monkeypatch.setattr(selfcheck, "_now", lambda: SUITE_NOW)


def _aged(path: Path, hours: float) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"scan")
    then = SUITE_NOW.timestamp() - hours * 3600
    os.utime(path, (then, then))
    return path


def _repaired(client) -> list[str]:
    reply = client.post("/debug/health/self-check")
    assert reply.status_code == 200, reply.text
    return reply.json()["repaired"]


def test_a_new_notebook_beside_an_old_folder_deletes_none_of_it(at_noon, signed_in):  # noqa: F811
    data = deps.get_config().data_dir
    old = [_aged(data / "uploads" / f"{n}.pdf", 50) for n in range(3)] + [_aged(data / "recordings" / "talk.webm", 50)]
    signed_in.post("/entries", json={"content": "The first note of the new one"})
    assert "Left 4 files from before this notebook was made where they are." in _repaired(signed_in)
    assert all(path.exists() for path in old)


def test_a_stray_waits_in_the_bin_where_a_restore_finds_it(at_noon, signed_in):  # noqa: F811
    """After a restore no row names what was attached since, and a later backup may still."""
    data = deps.get_config().data_dir
    kept = _attachment_path(_attach(signed_in, "default")[1])
    with closing(deps.get_db().session()) as session:
        session.connection().exec_driver_sql("UPDATE users SET created_at = datetime(created_at, '-9 days')")
        session.commit()
    files = [_aged(data / "uploads" / "late.pdf", 50), _aged(data / "recordings" / "late.webm", 50)]
    said = _repaired(signed_in)
    assert "Removed 1 attached file that no note named." in said
    assert not any(path.exists() for path in files) and kept.exists()
    held = backup_files._binned(data)
    assert {rel: held[rel].read_bytes() for rel in ("uploads/late.pdf", "recordings/late.webm")} == dict.fromkeys(("uploads/late.pdf", "recordings/late.webm"), b"scan")
    assert [stash.kind for stash in undo_bin.stashes(data)] == ["stray", "stray"]
