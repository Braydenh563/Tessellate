"""Source text: the sheets for note groups and for a note's further categories are run in node with stubs, since the
app's scripts share one page and cannot be imported.

Each test here was a behaviour seen wrong in the app: renaming the group on
screen emptied the list, a refused category stayed ticked, and Undo of a big
group's delete made it again with no notes.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

STUBS = """
const el = () => ({ children: [], firstChild: { className: "" }, attrs: {}, classList: { toggle() {}, add() {}, remove() {} },
  setAttribute(k, v) { this.attrs[k] = v; }, append(...x) { this.children.push(...x); }, appendChild(x) { this.children.push(x); },
  get lastChild() { return this.children.at(-1); }, insertBefore(x, at) { this.children.splice(this.children.indexOf(at), 0, x); } });
const box = { value: "" }, sent = [], undos = [];
globalThis.window = globalThis;
globalThis.document = { createElement: el };
globalThis.$ = (id) => (id === "note-search" ? box : el());
globalThis.noteSearch = "";
globalThis.loadEntries = globalThis.lazyScript = async () => {};
globalThis.savedWords = { read: async () => {} };
globalThis.renderSidebar = globalThis.toast = () => {};
globalThis.categoryNameProblem = () => ""; //: notes-list.js's, a boot file; the cap has its own test.
globalThis.nounCount = (n, w) => `${n} ${w}`;
globalThis.offerUndo = (_, said, back, again) => undos.push({ back, again });
globalThis.sheetRow = (icon, name, run) => Object.assign(el(), { name, run, children: [{ before() {} }] });
globalThis.categoryMark = el;
let sheet = null;
globalThis.openSheet = (made) => { const card = el(); made.build(card, () => {}); sheet = card.children[0].children; };
const press = (name) => sheet.find((row) => row.name.startsWith(name)).run();
"""


def _run(body: str):
    source = STUBS + (JS / "note-groups.js").read_text(encoding="utf-8") + f"\n(async () => {{{body}}})();"
    done = subprocess.run(["node", "-e", source], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_notes_box_follows_a_group_that_is_renamed_or_deleted():
    """The box kept `group:"Trip"` after the rename, so the group's notes vanished from the page showing them.
    And with the delete undone, the rename could not be: the group was made again under another id."""
    got = _run("""
      let group = { id: 1, name: "Trip", count: 2 };
      globalThis.apiJson = async (path, how) => { const at = how && Number(path.split("/")[2] || 0);
        if (at && at !== group?.id) throw new Error("gone");
        if (how?.method === "DELETE") return (group = null), { ids: [1, 2] };
        if (path === "/groups" && how) return (group = { id: 9, ...JSON.parse(how.body), count: 0 });
        if (how?.method === "PATCH") Object.assign(group, JSON.parse(how.body));
        return how ? { ...group } : [group].filter(Boolean).map((g) => ({ ...g })); };
      globalThis.promptDialog = async () => "Voyage"; globalThis.confirmDialog = async () => true;
      const out = [], say = () => out.push([box.value, noteSearch]);
      box.value = 'group:"Trip" boat';
      await openNoteGroupsSheet(); press("Trip"); await press("Rename"); say();
      await undos[0].back(); say();
      await openNoteGroupsSheet(); press("Trip"); await press("Delete"); say();
      await undos[1].back(); box.value = 'group:"Other"'; await undos[0].again(); out.push(box.value, group);
      console.log(JSON.stringify(out));""")
    assert got == [['group:"Voyage" boat'] * 2, ['group:"Trip" boat'] * 2, ["boat"] * 2, 'group:"Other"', {"id": 9, "name": "Voyage", "count": 0}]


def test_undoing_a_big_groups_delete_brings_every_note_back():
    """The route takes 2,000 ids a time; one request with more was refused after the empty group was made."""
    got = _run("""
      const ids = Array.from({ length: 4500 }, (_, i) => i + 1);
      globalThis.confirmDialog = async () => true;
      globalThis.apiJson = async (path, how) => { if (how?.body) sent.push(JSON.parse(how.body).ids?.length || 0);
        return !how ? [{ id: 1, name: "Big", count: 4500 }] : how.method === "DELETE" ? { ids } : { id: 2 }; };
      await openNoteGroupsSheet(); press("Big"); await press("Delete"); await undos[0].back();
      console.log(JSON.stringify(sent));""")
    assert got == [0, 2000, 2000, 500]


def test_a_refused_category_does_not_stay_ticked():
    """A ninth category is refused; it stayed ticked, and each press after it was refused too, so nothing more was saved."""
    got = _run("""
      globalThis.categoryMeta = new Map(["A", "B", "C"].map((n) => [n, {}]));
      globalThis.apiJson = async (path, how) => { const { categories } = JSON.parse(how.body);
        if (categories.length > 1) throw new Error("full"); return { also_in: categories }; };
      openNoteGroupsSheet({ id: 5, category: "A", also_in: [] }, "also");
      const ticks = () => sheet.filter((r) => r.attrs["aria-pressed"]).map((r) => `${r.name}:${r.attrs["aria-pressed"]}`);
      await press("B"); await press("C"); const full = ticks();
      await press("B"); await press("C"); const out = [full, ticks()];
      globalThis.apiJson = async () => ({ also_in: ["C"] });
      globalThis.promptDialog = async () => "c";
      await press("New"); out.push(ticks());
      console.log(JSON.stringify(out));""")
    assert got == [["B:true", "C:false"], ["B:false", "C:true"], ["B:false", "C:true"]]


def test_the_notes_box_finds_a_group_whose_name_has_quote_marks():
    """`groupQuery` leaves the marks out (they would end the quotes), so the comparison must as well."""
    source = (JS / "notes-list.js").read_text(encoding="utf-8")
    line = re.search(r"if \(query\.groups\.length && (!query\.groups\.every.*)\) return false;", source).group(1)
    fold = source[source.index("function foldText(") :].split("\n}\n", 1)[0] + "\n}\n"
    code = f"""{fold}const entry = {{ groups: ['The "big" trip'] }}; const no = (query) => {line};
console.log(JSON.stringify([no({{ groups: ["the big trip"] }}), no({{ groups: ["big trip"] }})]));"""
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(done.stdout) == [False, True]
