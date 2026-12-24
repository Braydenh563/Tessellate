"""Source text: the card and grid rules are CSS and DOM order, which only the page shows; the parser and name rules run for real.

Owner, 2026-12-21, Notes > Ask, model off, "notes with images in them": a card cut its picture to a strip and lost
its title, the answer drew every image three times with "|360|left" in the caption, a chip read its title twice, and
the Next chip quoted "your random ahh sketch note". Fixed clock."""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

from tessellate.ai import composer_holding, composer_items, study
from tests._app_js import frontend_text
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import _chat

ROOT = Path(__file__).resolve().parents[1]


def _node(script: str) -> object:
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_own_file_links_drop_the_size_and_align_suffix_from_the_alt():
    """Source text: the rule lives in att-chip.js, a classic script with no module export, so node runs its text."""
    att = (ROOT / "frontend/js/att-chip.js").read_text(encoding="utf-8")
    probe = "![Gary :D|360|left](/media/a.png) ![a|300x200|center|Sunset](/media/b.png) ![plain](/media/c.png) ![|200](/media/d.png)"
    out = _node(f"const window = globalThis;\n{att}\nconsole.log(JSON.stringify(ownFileLinks({json.dumps(probe)}).map((m) => m[2])));")
    assert out == ["Gary :D", "a Sunset", "plain", ""]


def test_a_chip_names_a_note_once_and_keeps_an_image_only_note_by_its_alt():
    text = frontend_text("chat-attach.js")
    start = text.index("function flattenNoteMarkdown")
    body = text[start : text.index("\n}\n", start) + 3]
    shell = frontend_text("shell-reminders.js")
    links = shell[shell.index("const wikiLinks = {") :]
    links = links[: links.index("\n};\n") + 4]
    script = ("const previewBlocks = (s) => s, stripFrontmatter = (s) => s;\n" + links + body +
              "\nconsole.log(JSON.stringify([flattenNoteMarkdown('Gary :D\\n\\n![Gary :D](/media/a.png)'),"
              "flattenNoteMarkdown('![A heron](/media/a.png)'), flattenNoteMarkdown('Girl\\n\\n![x.jpg](/media/a.png) and more'),"
              "flattenNoteMarkdown('Trip\\n\\n![[Plan.pdf]]'), flattenNoteMarkdown('![[Plan.pdf]]')]));")
    #: A file shown in place is a picture's rule: "Trip !Plan.pdf" headed Connections (2026-12-22).
    assert _node(script) == ["Gary :D", "A heron", "Girl and more", "Trip", "Plan.pdf"]
    assert study.note_title("![[Plan.pdf]]") == "Plan.pdf"


def test_a_composed_picture_item_is_titled_without_the_layout_suffix():
    links = composer_items._links("![Gary :D|360|left](/media/e74cd96d71f24acf8184951be55f7df1.png)")
    assert links[0]["title"] == "Gary :D"


def test_the_notes_with_images_answer_names_titles_and_the_chip_opens_the_title(client, session, monkeypatch):
    pin_clock(monkeypatch, dt.datetime(2026, 12, 21, 10, 0))
    client.post("/entries", json={"content": "random ahh sketch\n\nA quick doodle.\n\n![random ahh sketch|360|left](/media/4d6fbcbd486d4601a9b91db6d86c7193.png)"})
    client.post("/entries", json={"content": "Gary The Moss Monster :D\n\n![Gary The Moss Monster :D|360|left](/media/e74cd96d71f24acf8184951be55f7df1.png)"})
    out = _chat(client, "notes with images in them")
    assert "your random ahh sketch note" not in out["text"], out["text"]
    nexts = [c for g in out["grounding"] for c in g.get("next") or []]
    assert "Open “random ahh sketch”" in nexts or "Open “Gary The Moss Monster :D”" in nexts, nexts
    assert not any("your " in c for c in nexts), nexts
    assert composer_holding  # the module under test is the one the route used


def test_a_record_card_shows_its_picture_whole_beside_the_words_and_never_in_the_clamped_text():
    """Source text: the box and the DOM move are drawn by the browser; the measured heights are in the commit report."""
    js = frontend_text("reply-kit.js")
    #: L-chat-2422: the thumb leaves the text (or the title) before the clamp is read, whether or not a toggle is added.
    assert 'body.after(...body.querySelectorAll(":scope > img.entry-row-thumb"))' in js
    assert 'body.after(...li.querySelectorAll(":scope > .entry-title > img.entry-row-thumb"))' in js
    css = (ROOT / "frontend/css/reply-kit-lazy.css").read_text(encoding="utf-8")
    assert "li.record-card > .entry-content .cm-md-figure" in css
    #: L-chat-2422: the card's own inline pictures, not only an editor figure; 110px of one held "Show more" on a short note.
    assert "li.record-card > .entry-content .thumb-wrap" in css and "li.record-card > .entry-content img.entry-inline-image" in css
    assert "!body.textContent.trim()) return;" in js
    assert "li.record-card > .entry-row-thumb" in css and "object-fit: contain" in css


def test_a_picture_the_grid_already_shows_is_not_drawn_again_inline_or_as_a_thumb():
    """Source text: both draw paths need a browser; the call sites are what a refactor drops."""
    ground = frontend_text("answer-ground.js")
    assert "if (itemsPanel) return;" in ground and "showPictures" in ground
    ask = frontend_text("ask-compose.js")
    assert 'answerPanels.some((panel) => panel.panel === "items")' in ask
