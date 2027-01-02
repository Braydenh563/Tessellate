"""Lane P, part 1 (the owner, 2026-12-13: "when I hover over note hyperlinks in chats the popup for the note shows,
but that doesnt happen for anything else like boards, maps, documents, files, images, diagrams"). Every app link a
reply names peeks through the one citation peek and the one wiring (`openCitationPeek.forLink`), with the kind's
glyph, title, first words, date and an Open button named for the kind; a phone's first press shows it. Measured in
the running app at 1440 and 390, light and dark: 8 of 8 linked kinds peek (before: 1, the note)."""

from __future__ import annotations

import re
import shutil

import pytest

from tests._app_js import frontend_text
from tests.test_router import _run
from tests._js_run import function, run

PEEK = frontend_text("js/citation-peek.js")
THINGS = frontend_text("js/things.js")
KIT = frontend_text("js/reply-kit.js")
ROUTER = frontend_text("js/router.js")
CSS = frontend_text("css/reply-kit-lazy.css")


def test_every_app_link_in_a_reply_is_wired_to_the_one_peek():
    assert "querySelectorAll('a[href^=\"#/\"]:not(.reply-panel a)')" in KIT
    assert "openCitationPeek.forLink(link);" in KIT, "a link that is not a note's is wired by the shared peek"
    assert "openCitationPeek.forLink(link, () => {" in KIT, "a note link keeps its own door through the same wiring"
    assert 'link.addEventListener("mouseenter"' not in KIT, "no second hover wiring in reply-kit.js"
    #: `kinds` is the attached-file peek's tile table (the owner, 2026-12-13), on the same name.
    assert "Object.assign(openCitationPeek, { forLink: linkPeek, openAddress: linkPeekOpen, restore: linkPeekRestore, kinds: KIND_PEEK, prose: PROSE_TYPES });" in PEEK


@pytest.mark.parametrize(("kind", "glyph", "what"), [
    ("board", "ph-squares-four", "board"), ("map", "ph-tree-structure", "mind map"),
    ("document", "ph-file-text", "document"), ("diagram", "ph-flow-arrow", "diagram"),
    ("code", "ph-code", "code file"), ("image", "ph-image", "image"),
    ("file", "ph-paperclip", "file"), ("recording", "ph-microphone", "recording"),
])
def test_each_kind_has_its_glyph_and_its_open_button(kind, glyph, what):
    #: The glyph and the word are the one table's (things.js, L-general-3334), not a list of the peek's own.
    listed = PEEK.split("const KIND_PEEK = Object.fromEntries(", 1)[1].split("\n  );", 1)[0]
    assert f'"{kind}"' in listed and "thingIcon.glyph(kind)" in listed and "thingKind(kind).one" in listed
    assert re.search(rf'^ *{kind}: \{{\s*icon: "{glyph.replace(chr(45), chr(58), 1)}",\s*one: "{what}"', THINGS, re.M)
    #: The foot's button is the peek's own: "Open " and the kind's word.
    assert "smallButton(`ph:arrow-square-out Open ${source.what || \"note\"}`" in PEEK


def test_the_card_carries_glyph_picture_date_and_door():
    #: A note link's tile is the note glyph when none is passed (the owner, 2026-12-13).
    assert "if (glyph) number.replaceChildren(" in PEEK and "const glyph = source.glyph ||" in PEEK
    assert 'className: "citation-peek-thumb", src: mediaSrc(source.thumb), alt: ""' in PEEK
    #: The date says which it is: made, and edited when another day (the owner, 2026-12-13).
    assert "entry: { content: said.content || category, category, created_at: said.made || said.when, edited_at: said.edited }" in PEEK
    assert "open: said.open" in PEEK
    #: A picture never wider than the card nor stretched by the preview's column.
    rule = CSS.split(".citation-peek-thumb {", 1)[1].split("}", 1)[0]
    for decl in ("align-self: flex-start;", "max-width: 100%;", "max-height: calc(var(--control-h-touch) * 4);", "object-fit: contain;"):
        assert decl in rule


def test_a_phone_press_shows_the_card_and_a_second_press_goes():
    body = PEEK.split("function linkPeek(", 1)[1].split("const linkPeekOpen", 1)[0]
    assert 'touch = event.pointerType === "touch";' in body
    assert "if (citationPeekState.link === link && citationPeekState.pinned) return void closeCitationPeek();" in body
    assert "event.preventDefault();" in body and "show(true);" in body
    #: Keyboard: focus shows it, as a note link's does; Escape is the panel's own.
    assert "if (!citationPeekState.restoring && !touch) show();" in body


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(("hash_", "section"), [
    ("#/library/board/2", "board:2"), ("#/library/image/4", "image:4"),
    ("#/library/file/5", "file:5"), ("#/library/recording/6", "recording:6"),
])
def test_every_linked_kind_is_an_address_the_router_reads(hash_, section):
    assert _run(f'routeEntry("{hash_}")') == {"tab": "library", "section": section}
    assert _run(f'routeHash({{tab: "library", section: "{section}"}})') == hash_


def test_the_router_opens_a_library_item_as_its_card_does():
    source = function("router.js", "routerOpen") + "\n" + function("citation-peek.js", "itemDoor")
    stands = """
    const did = [], OVERLAY_TABS = ["Manual", "Statistics"]; let routerReplacing = false;
    const document = { body: { dataset: { tab: "dashboard" } } }, ensureModule = async (m) => did.push(m);
    const openCitationPeek = { restore: (k, id) => did.push(["restore", k, id]), openAddress: (a) => did.push(["open", a]) };
    const openHistoryEntry = (e) => did.push(["history", e.section]), openUpload = (id) => did.push(["upload", id]);
    const openLibraryItem = (item) => did.push(["item", item.id]), itemGone = (w) => () => did.push(["gone", w]);
    const openLightbox = () => did.push(["lightbox"]), mediaSrc = (path) => path;
    """
    seen = run(source, stands, """
    const out = [];
    for (const [section, boot] of [["file:3", true], ["recording:4", false], ["image:5", false], ["board:6", false]]) {
      did.length = 0; await routerOpen({ tab: "library", section }, boot); out.push([...did]);
    }
    //: The card's own Open button is the same item's door.
    did.length = 0; await itemDoor("recording", 3, "a", { id: 3 })(); out.push([...did]);
    //: A file opens in the viewer: through the Library it came straight back here (L-general-10652).
    did.length = 0; await itemDoor("file", 3, "a", { id: 3 })(); out.push([...did]);
    return out;
    """)
    assert seen == [
        ["replyKit", ["restore", "file", "3"]],
        ["replyKit", ["open", "#/library/recording/4"]],
        ["replyKit", ["open", "#/library/image/5"]],
        [["history", "board:6"]],
        ["libraryList", ["item", 3]],
        [["lightbox"]],
    ]


@pytest.mark.parametrize(("list_", "kind", "glyph"), [
    ("reminders", "reminder", "ph-alarm"), ("notes/goals", "goal", "ph-target"),
    ("library/links", "bookmark", "ph-bookmark-simple"), ("library/contacts", "contact", "ph-address-book"),
])
def test_a_reminder_goal_bookmark_and_contact_peek_too(list_, kind, glyph):
    """"hovering over links to reminders in the chat doesnt show a popup" (the owner, 2026-12-25)."""
    address = re.search(r"const PEEKED = /(.+)/;", PEEK).group(1).replace("\\/", "/")
    assert re.match(address, f"#/{list_}/12") and not re.match(address, f"#/{list_}")
    kinds = PEEK[PEEK.index("const ROW_KINDS = {") : PEEK.index("};", PEEK.index("const ROW_KINDS = {"))]
    assert f'"{kind}"' in kinds and list_ in kinds
    reads = PEEK[PEEK.index("const ROW_READS = {") : PEEK.index("\n  };", PEEK.index("const ROW_READS = {"))]
    assert re.search(rf"\b{kind}\b", reads), "each kind says how its row is read"
    assert re.search(rf"\b{glyph[3:]}\b", THINGS)
