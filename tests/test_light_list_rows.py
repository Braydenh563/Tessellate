"""Source text: the card's late read is page code, so it is lifted and run under node with a fake list.

A start asked for every note's links and filing offers, for cards nobody had scrolled to: on 2,000 notes that
was half of what the list downloaded, and one query a note with an offer. The background pages now say how
many links a row has (`?light=1`) and the card that is drawn reads its own."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from sqlalchemy import event

from tessellate.core.database import Entry
from tests._app_js import with_pieces
from tests._js_run import function, run

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _notebook(client, session, notes: int = 12) -> list[int]:
    """`notes` notes: a chain of links over the first half, a waiting offer on every third, one of them taken."""
    ids = [client.post("/entries", json={"content": f"note number {i}", "category": "Work"}).json()["id"] for i in range(notes)]
    for a, b in zip(ids[: notes // 2], ids[1 : notes // 2]):
        client.post(f"/entries/{a}/links", json={"target_id": b})
    for i, id_ in enumerate(ids):
        offer = {"title": "", "links": [{"id": ids[(i + 1) % notes], "name": "next", "type": "related", "why": "It is next"}]}
        session.get(Entry, id_).filing_offer = json.dumps(offer) if i % 3 == 0 else ""
    session.commit()
    return ids


def _list(client, extra: str = "") -> list[dict]:
    return client.get(f"/entries?limit=1000&preview=300{extra}").json()


def test_a_light_row_is_the_whole_row_without_its_links_and_offer(client, session):
    _notebook(client, session)
    whole, light = _list(client), _list(client, "&light=1")
    assert any(row["links"] for row in whole) and any(row.get("filing_offer") for row in whole)
    for full, row in zip(whole, light, strict=True):
        assert row["links"] == [] and "filing_offer" not in row
        assert row.get("links_total", 0) == len(full["links"])
        if full["links"] or full.get("filing_offer"):
            assert row["trimmed"] is True
        assert "trimmed" not in full and "links_total" not in full
        left = {"links", "filing_offer", "trimmed", "links_total"}
        assert {k: v for k, v in row.items() if k not in left} == {k: v for k, v in full.items() if k not in left}


def test_a_page_of_offers_is_one_read_not_one_a_note(client, session):
    def reads(notes):
        _notebook(client, session, notes)
        asked = []
        engine = session.get_bind()
        listen = lambda *args: asked.append(args[2])  # noqa: E731
        event.listen(engine, "before_cursor_execute", listen)
        try:
            _list(client)
        finally:
            event.remove(engine, "before_cursor_execute", listen)
        return len(asked)

    assert reads(6) == reads(30)


def _piece(pattern: str) -> str:
    text = with_pieces("notes-list.js") + with_pieces("notes-list-load.js") + (JS / "note-cards-late.js").read_text(encoding="utf-8")
    match = re.search(pattern, text, re.M | re.S)
    assert match, pattern
    return match.group(0)


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_filters_and_counts_of_light_rows_are_the_whole_lists(client, session):
    _notebook(client, session)
    names = ("foldText", "parseNoteQuery", "noteQueryIsEmpty", "matchesTagCount", "noteFold", "matchesSearch")
    source = "\n".join(
        [_piece(rf"^const {name} =.*?;\n") for name in ("LIVE_QUERY_RE", "ENGINE_QUERY_RE", "TAG_COUNT_RE", "_noteFolds", "_noteQueryParsed")]
        + [_piece(rf"^function {name}\(.*?^\}}\n") for name in names]
        + [_piece(r"^noteFold\.links = .*?;")]
    )
    got = _node(f"""
let noteSearch = "is:linked";
const NOTE_FLAGS = ["linked"], noteEngine = {{ bodyIds: () => null }}, noteSemanticLoaded = () => false, noteSortName = (e) => e.title || "";
{source}
const kept = (rows) => rows.filter(matchesSearch).map((e) => e.id);
process.stdout.write(JSON.stringify([kept({json.dumps(_list(client))}), kept({json.dumps(_list(client, "&light=1"))})]));
""")
    assert got[0] and got[0] == got[1]


def _late(body: str):
    pieces = "\n".join(
        [_piece(r"^const REFRESH_ENTRIES_MAX = \d+;"), "const answerFilingOffer = () => {};", "const fitNoteMetas = () => {};", "const pageArrives = { soon: (_, work) => work };", "const $ = () => null;",
         _piece(r"^answerFilingOffer\.rest = .*?^\};\n"), _piece(r"^Object\.assign\(answerFilingOffer\.rest, \{.*?^\}\);\n")]
    )
    return _node(f"""
{pieces}
const rows = Array.from({{ length: 400 }}, (_, i) => ({{ id: i + 1, links: [], links_total: 1, trimmed: true }}));
const noteWindow = {{ items: rows.map((row) => [row, 0]) }}, asked = [], drawn = [];
let fail = false;
const apiJson = async (url) => {{
  const ids = url.match(/ids=([\\d,]+)/)[1].split(",").map(Number);
  asked.push(ids);
  if (fail) throw new Error("offline");
  return ids.filter((id) => id !== 7).map((id) => ({{ id, links: [{{ entry_id: id }}], filing_offer: id === 1 ? {{ title: "One" }} : undefined }}));
}};
const later = () => new Promise((done) => setTimeout(done, 10));
const draw = (from, to) => {{ for (const row of rows.slice(from, to)) if (row.trimmed) answerFilingOffer.rest(row, () => drawn.push(row.id)); }};
(async () => {{ {body} }})().then((out) => process.stdout.write(JSON.stringify(out)));
""")


def test_the_cards_of_one_draw_are_one_read_with_the_next_rows_behind_them():
    got = _late("""
draw(0, 30); draw(0, 2);
await later();
const first = { asked: asked.length, ids: asked[0].length, drawn: drawn.length, row: rows[0], gone: rows[6].trimmed, ahead: rows[54].trimmed, past: rows[55].trimmed };
draw(30, 55);
await later();
const again = asked.length;
draw(199, 200); await later();
return { ...first, again, middle: asked[1] };
""")
    assert (got["asked"], got["ids"]) == (1, 55)
    assert got["drawn"] == 31  # note 7 is gone from the answer; notes 1 and 2 were drawn twice
    assert got["row"] == {"id": 1, "links": [{"entry_id": 1}], "filing_offer": {"title": "One"}}
    assert got["gone"] is True and got["past"] is True and "ahead" not in got
    assert got["again"] == 1, "the rows read ahead asked again"
    assert sorted(got["middle"]) == list(range(175, 226))  # a jump into the list, scrolled either way from there


def test_a_cards_links_keep_their_order_however_many_notes_are_asked_for(client, session):
    ids = _notebook(client, session)
    for other in (ids[9], ids[7], ids[11]):
        client.post(f"/entries/{other}/links", json={"target_id": ids[2]})
        client.post(f"/entries/{ids[2]}/links", json={"target_id": other - 1})
    links = lambda rows: [link["link_id"] for row in rows if row["id"] == ids[2] for link in row["links"]]  # noqa: E731
    whole = links(_list(client))
    assert whole == sorted(whole) and len(whole) > 4
    assert links(client.get(f"/entries?ids={ids[2]}").json()) == whole


def test_one_note_read_whole_lists_its_links_in_the_lists_order(client, session):
    # The whole read keeps the newest hundred links; it gave them newest first, so a card's links swapped ends the
    # first time its note was read whole.
    ids = [client.post("/entries", json={"content": f"Note {n}"}).json()["id"] for n in range(4)]
    for other in ids[1:]:
        client.post(f"/entries/{ids[0]}/links", json={"target_id": other})
    listed = [link["link_id"] for link in client.get(f"/entries?ids={ids[0]}").json()[0]["links"]]
    whole = [link["link_id"] for link in client.get(f"/entries/{ids[0]}").json()["links"]]
    assert len(listed) == 3
    assert whole == listed


def test_a_long_draw_asks_no_more_ids_than_the_route_takes_and_reads_every_row():
    got = _late("draw(0, 400); await later(); await later(); return { sizes: asked.map((ids) => ids.length), left: rows.filter((row) => row.trimmed).length };")
    assert max(got["sizes"]) <= 200 and got["left"] == 1


def test_a_read_that_fails_is_asked_again_by_the_next_draw():
    got = _late("""
fail = true; draw(0, 3); await later();
const after = { trimmed: rows[0].trimmed, drawn: drawn.length };
fail = false; draw(0, 3); await later();
return { ...after, asked: asked.length, links: rows[0].links.length };
""")
    assert got == {"trimmed": True, "drawn": 0, "asked": 2, "links": 1}


#: A page whose unknown names answer to any read or call, for the two big functions below.
PAGE_STANDS = r"""
const anything = new Proxy(function () {}, {
  get: (_, key) => (key === Symbol.toPrimitive ? () => ""
    : key === Symbol.iterator ? () => [][Symbol.iterator]() : key === "then" ? undefined : anything),
  apply: () => anything, construct: () => anything,
});
const own = {};
const scope = new Proxy(own, {
  has: () => true,
  get: (_, key) => (key === Symbol.unscopables ? undefined : key in own ? own[key] : key in globalThis ? globalThis[key] : anything),
});
"""


def test_the_first_page_is_whole_and_the_pages_behind_it_are_light():
    #: The list's own loader over three pages, then a card drawn for a trimmed row and for a whole one, in node.
    source = "\n".join([function("notes-list-load.js", "_loadEntries"), function("entry-card.js", "entryItem")])
    got = run(f"with (scope) {{\n{source}\nglobalThis.page = {{ _loadEntries, entryItem }}; }}", PAGE_STANDS + r"""
    const asked = [], rest = [];
    Object.assign(own, { _entriesLoadGeneration: 0, allEntries: [], noteSearch: "", ENTRIES_FIRST_PAGE: 2, ENTRIES_PAGE_SIZE: 2, NOTE_CARD_WHOLE: "&whole_upto=1200" });
    own.api = async (url) => {
      asked.push(url);
      const next = asked.length < 3 ? String(asked.length) : "";
      return { json: async () => [{ id: asked.length }], headers: { get: (name) => (name === "X-Next-Cursor" ? next : "3") } };
    };
    own.notesListIdle = async () => {};
    own.answerFilingOffer = Object.assign(() => {}, { rest: (entry) => rest.push(entry.id), late: () => {}, chips: () => {} });
    """, """
    await page._loadEntries();
    for (const trimmed of [true, false]) page.entryItem({ id: trimmed ? 41 : 42, trimmed, content: "A note", tags: [], links: [], attachments: [] });
    return { asked, rest };
    """)
    first, *behind = got["asked"]
    assert len(behind) == 2
    assert "preview=300" in first and "light" not in first
    assert all("preview=300" in url and "&light=1" in url for url in behind), behind
    assert got["rest"] == [41], "only a trimmed row's card reads its own links"
