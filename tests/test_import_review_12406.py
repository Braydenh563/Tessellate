"""Three faults a review found in the vault import and the bin's Restore all."""

import io
import shutil
import threading
import zipfile

import pytest

from tests._js_run import function, run

NOTES = {"vault/One.md": "first note\n", "vault/sub/Two.md": "---\ntags: [a]\n---\nsecond note\n"}
PICTURE = ("vault/attachments/p.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32)


def _vault(client, **query):
    files = [("files", (name, text.encode())) for name, text in NOTES.items()] + [("files", PICTURE)]
    params = "".join(f"&{key}={value}" for key, value in query.items())
    return client.post(f"/import/app?source=obsidian{params}", files=files).json()


def _markdown(client, names=NOTES):
    return client.post("/import/markdown", files=[("files", (name, text.encode())) for name, text in names.items()])


def _count(client) -> int:
    return len(client.get("/entries").json())


def test_notes_markdown_import_brought_in_are_already_here_to_the_vault_reader(client) -> None:
    first = _markdown(client).json()
    assert first["imported"] == 2
    seen = _vault(client, dry_run=1)
    assert [row["already"] for row in seen["notes"]] == [True, True]
    said = _vault(client)
    assert (said["imported"], said["already"]) == (0, 2)
    assert _count(client) == 2


def test_an_edited_file_still_comes_in(client) -> None:
    _markdown(client, {"vault/One.md": "an older text\n"})
    said = _vault(client)
    assert said["imported"] == 2


def test_a_zipped_vault_knows_the_markdown_import_s_notes_too(client) -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, text in NOTES.items():
            archive.writestr(name, text)
    first = client.post("/import/markdown", files={"files": ("v.zip", out.getvalue())}).json()
    assert first["imported"] == 2
    said = client.post("/import/app?source=obsidian", files={"files": ("v.zip", out.getvalue())}).json()
    assert (said["imported"], said["already"]) == (0, 2)


def test_markdown_imports_take_the_one_write_turn(client) -> None:
    from tessellate.entry import importer

    done = threading.Event()
    with importer.WRITING:
        sent = threading.Thread(target=lambda: (_markdown(client), done.set()))
        sent.start()
        assert not done.wait(1.5), "it wrote while another import held the turn"
    sent.join(30)
    assert done.is_set() and _count(client) == 2


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_restore_all_goes_on_until_the_bin_is_empty_and_is_one_undo() -> None:
    stands = """
    const bin = [1, 2, 3, 4, 5].map((id) => ({ id, subtype: "note", title: "n" + id }));
    const asked = [], undo = [];
    const binRoutes = (item) => ({ noun: "note", restore: `/r/${item.id}`, bin: `/b/${item.id}`, redraw: null });
    const apiJson = async (path) => { asked.push(path); const id = Number(path.split("/")[2]);
      if (id === 2) throw Object.assign(new Error("held"), { status: 409 });
      bin.splice(bin.findIndex((i) => i.id === id), 1); return {}; };
    const pushUndo = (what) => undo.push(what), toast = () => {}, nounCount = (n, w) => `${n} ${w}s`;
    const loadLibrary = async () => {}, loadEntries = async () => {}, loadReminders = async () => {};
    const renderLibraryImagesGallery = async () => {};
    const more = async () => bin.slice(0, 2);
    """
    said = run(
        function("library-create-skills.js", "bringBack"),
        stands,
        "const n = await bringBack(await more(), more); return { n, undo, left: bin.map((i) => i.id), asked: asked.length };",
    )
    assert said == {"n": 4, "undo": ["Restored 4 items from the bin"], "left": [2], "asked": 9}


def test_restore_all_asks_for_the_rest_and_says_the_count() -> None:
    """Source text: the Restore all press is wiring inside `onSurface`, which node cannot run on its own."""
    from tests._js_run import JS

    text = (JS / "library-cards.js").read_text(encoding="utf-8")
    handler = text[text.index('$("library-bin-restore")') : text.index('$("library-bin-empty")')]
    assert "bringBack(await binnedItems(), binnedItems)" in handler and "toast(`Restored ${nounCount(" in handler
