"""Editing one item of a Settings list in its own row (the owner, 2026-12-22: "there is no way to cancel edits on writing guides in
settings and it just pastes it below in the form"). `row-edit.js` is the one editor; its behaviour runs here in node over a small DOM."""

import json
import re
import subprocess

import pytest

from tests._app_js import JS_DIR, index_html_text

DOM = r"""
let active = null, asked = [], answer = true, undo = [];
class El {
  constructor(tag) { this.tagName = tag.toUpperCase(); this.kids = []; this.dataset = {}; this.style = {}; this.on = {}; this.attrs = {}; this.set = new Set(); this.textContent = ""; this.value = ""; this.offsetHeight = 40;
    this.classList = { add: (c) => this.set.add(c), remove: (c) => this.set.delete(c), contains: (c) => this.set.has(c), toggle: (c, on) => (on ? this.set.add(c) : this.set.delete(c)) }; }
  set className(v) { this.set = new Set(v.split(" ").filter(Boolean)); }
  get className() { return [...this.set].join(" "); }
  get children() { return this.kids; }
  append(...kids) { for (const k of kids) { k.remove?.(); k.parent = this; this.kids.push(k); } }
  appendChild(k) { this.append(k); return k; }
  remove() { if (this.parent) this.parent.kids = this.parent.kids.filter((k) => k !== this); this.parent = null; }
  replaceChildren(...kids) { for (const k of this.kids) k.parent = null; this.kids = []; this.append(...kids); }
  setAttribute(n, v) { this.attrs[n] = v; }
  toggleAttribute(n, on) { if (on) this.attrs[n] = ""; else delete this.attrs[n]; }
  addEventListener(n, run) { (this.on[n] ||= []).push(run); }
  fire(n, more = {}) { const e = { type: n, defaultPrevented: false, stopped: false, preventDefault() { this.defaultPrevented = true; }, stopPropagation() { this.stopped = true; }, ...more }; for (const run of this.on[n] || []) run(e); return e; }
  all() { return this.kids.flatMap((k) => [k, ...k.all()]); }
  contains(k) { return k === this || this.all().includes(k); }
  querySelectorAll(sel) { return this.all().filter((k) => (sel === "[data-row-edit]" ? "rowEdit" in k.dataset : sel.startsWith("button") ? k.tagName === "BUTTON" && (sel === "button" || !k.type) : false)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  closest() { return null; }
  scrollIntoView() {}
  focus() { active = this; }
}
const document = { createElement: (t) => new El(t), get activeElement() { return active; } };
const window = {}, innerHeight = 900;
const getComputedStyle = () => ({ position: "static" });
const smallButton = (label, title, run) => { const b = new El("button"); b.textContent = label; b.addEventListener("click", run); return b; };
const confirmDialog = async (q) => { asked.push(q); return answer; };
const offerUndo = (what, said, back, again) => undo.push([what, said]);
const tick = () => new Promise((r) => setTimeout(r, 0));
"""

PAGE = r"""
const { row, button, fill, open } = window.rowEdit;
const list = new El("ul"); list.id = "things";
let items = [{ name: "One", body: "first" }, { name: "Two", body: "second" }], wrote = 0, fail = "";
const draw = () => fill(list, items.map((it) => { const li = row(new El("li"), it.name); li.append(button("Edit", () => edit(it))); return li; }));
const edit = (it) => open({ list, key: it.name, label: `the ${it.name} thing`, title: `Edit ${it.name}`,
  fields: [{ name: "name", label: "Name", value: it.name, required: "It needs a name." }, { name: "body", label: "Body", value: it.body, rows: 3 }],
  check: ({ name }) => (items.some((o) => o !== it && o.name === name) ? ["Taken.", "name"] : ""),
  save: async (now) => { if (fail) throw new Error(fail); wrote += 1; items = items.map((o) => (o === it ? now : o)); draw(); return { key: now.name }; } });
const form = () => list.all().find((k) => k.classList.contains("row-editor"));
const input = (name) => list.all().find((k) => k.id === `row-edit-${name}`);
const type = (name, words) => { input(name).value = words; form().fire("input"); };
const press = async (word) => { form().all().find((k) => k.tagName === "BUTTON" && k.textContent === word).fire("click"); await tick(); };
const send = async () => { form().fire("submit"); await tick(); };
const esc = async () => { const e = form().fire("keydown", { key: "Escape" }); await tick(); return e; };
const said = () => form().all().find((k) => k.classList.contains("status")).textContent;
const focusRow = () => list.kids.find((li) => li.contains(active))?.dataset.rowKey;
draw();
"""


def run(script: str):
    source = (JS_DIR / "row-edit.js").read_text(encoding="utf-8")
    code = f"{DOM}\n{source}\n{PAGE}\n(async () => {{ {script} }})().catch((e) => {{ console.error(e); process.exit(1); }});"
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_edit_opens_in_the_items_own_row_with_its_words() -> None:
    out = run("""await edit(items[1]); console.log(JSON.stringify([list.kids[1].contains(form()), list.kids[0].contains(form()),
      input("name").value, input("body").value, active === input("name"), list.kids[1].classList.contains("has-row-editor")]));""")
    assert out == [True, False, "Two", "second", True, True]


def test_cancel_and_escape_leave_unchanged_words_without_a_question_and_focus_the_row() -> None:
    out = run("""await edit(items[1]); await press("Cancel"); const a = [!form(), focusRow()];
      await edit(items[1]); const e = await esc(); console.log(JSON.stringify([a, !form(), focusRow(), e.stopped, e.defaultPrevented, asked, wrote]));""")
    assert out == [[True, "Two"], True, "Two", True, True, [], 0]


def test_unsaved_words_are_asked_about_once_and_kept_when_the_person_says_so() -> None:
    out = run("""await edit(items[0]); type("body", "changed"); const dirty = form().classList.contains("is-dirty");
      answer = false; form().fire("keydown", { key: "Escape" }); form().fire("keydown", { key: "Escape" }); await tick(); await tick();
      const kept = [asked.length, input("body").value]; answer = true; await press("Cancel");
      console.log(JSON.stringify([dirty, kept, !form(), items[0].body, asked[0]]));""")
    assert out == [True, [1, "changed"], True, "first", "Discard your changes to the One thing?"]


def test_opening_another_row_asks_about_the_words_in_the_first() -> None:
    out = run("""await edit(items[0]); type("body", "changed"); answer = false; await edit(items[1]);
      const stayed = list.kids[0].contains(form()); answer = true; await edit(items[1]);
      console.log(JSON.stringify([stayed, list.kids[1].contains(form()), list.all().filter((k) => k.classList.contains("row-editor")).length]));""")
    assert out == [True, True, 1]


def test_save_writes_a_rename_and_focus_goes_to_the_renamed_row() -> None:
    out = run("""await edit(items[1]); type("name", "Deux"); await send(); await tick();
      console.log(JSON.stringify([!form(), items.map((i) => i.name), wrote, focusRow(), list.kids.length]));""")
    assert out == [True, ["One", "Deux"], 1, "Deux", 2]


def test_an_empty_or_taken_name_is_said_beside_the_form_and_nothing_is_written() -> None:
    out = run("""await edit(items[1]); type("name", "  "); await send(); const empty = [said(), "aria-invalid" in input("name").attrs];
      type("name", "One"); await send(); const taken = said(); fail = "The server said no."; type("name", "Three"); await send(); await tick();
      console.log(JSON.stringify([empty, taken, said(), Boolean(form()), wrote]));""")
    assert out == [["It needs a name.", True], "Taken.", "The server said no.", True, 0]


def test_nothing_changed_saves_nothing() -> None:
    assert run('await edit(items[1]); await send(); console.log(JSON.stringify([!form(), wrote]));') == [True, 0]


def test_a_list_drawn_again_keeps_the_open_words_and_the_focus() -> None:
    out = run("""await edit(items[1]); type("body", "half written"); input("body").focus(); draw();
      const a = [input("body").value, active === input("body"), list.kids[1].contains(form())];
      items = [items[0]]; draw(); console.log(JSON.stringify([a, input("body").value, list.kids.length]));""")
    assert out == [["half written", True, True], "half written", 2]


#: Every list Settings lets a person edit: the function its Edit runs, and the file it is in (a memory line goes through `adaptEditing` too).
EDITS = {
    "editGuide": "settings-controls-about.js",
    "editSkill": "skill-editor.js",
    "editTemplate": "settings-templates.js",
    "editPersona": "personas-pane.js",
    "learnedEdit": "settings-controls-learned.js",
    "adaptEditing": "settings-controls-adapt.js",
}


@pytest.mark.parametrize(("name", "file"), EDITS.items())
def test_every_settings_list_edits_through_the_one_editor(name: str, file: str) -> None:
    source = (JS_DIR / file).read_text(encoding="utf-8")
    body = source[source.index(f"function {name}(") :]
    body = re.split(r"\n  (?:async )?function ", body[20:], maxsplit=1)[0]
    assert "rowEdit.open(" in body, f"{file} {name}: an item is edited in its row (rowEdit)"
    assert "promptDialog(" not in body


def test_an_add_form_has_no_edit_state() -> None:
    """The form holds a new item's words only, so there is nothing in it to cancel and no "Save changes" word on its button."""
    html = index_html_text()
    for gone in ('id="skill-cancel"', 'id="template-cancel"', "data-cancel"):
        assert gone not in html
    for name in ("guide-save", "skill-add", "template-add", "persona-add"):
        assert re.search(rf'<button[^>]*id="{name}"[^>]*>\s*Add', html), name


def test_the_page_guard_reads_an_open_row() -> None:
    assert ".row-editor.is-dirty" in (JS_DIR / "navigation.js").read_text(encoding="utf-8")


def test_every_edit_button_names_its_item_and_a_wrong_field_is_marked() -> None:
    """The audit of 2026-12-22: a list of buttons all called "Edit", and `aria-invalid=""`, which means not invalid. Read from the
    source: the names come from data this file has no server for."""
    source = (JS_DIR / "row-edit.js").read_text(encoding="utf-8")
    assert 'edit.setAttribute("aria-label", `Edit ${name}`)' in source
    for path in JS_DIR.glob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert 'toggleAttribute("aria-invalid"' not in text, path.name
        assert not re.search(r"rowEdit\.button\(\"", text), path.name


def test_no_sheet_hides_things_by_a_shared_state_name_alone() -> None:
    """`.is-editing > :not(.row-editor)` came with Settings and hid the form of every note opened for editing after it,
    until the page was loaded again. A rule that hides something names the component it hides it in."""
    named = re.compile(r"#[\w-]+|\.(?!(?:is|has)-)[\w-]+|(?<![\w.#:-])[a-z][\w-]*(?![\w(-])")
    found = []
    for sheet in sorted((JS_DIR.parent / "css").glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        for selector, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", text):
            if "display: none" not in body:
                continue
            bare = selector
            while (less := re.sub(r":(?:not|has)\([^()]*\)", "", bare)) != bare:
                bare = less
            found += [f"{sheet.name}: {one.strip()}" for one in re.split(r",(?![^()]*\))", bare) if re.search(r"\.(is|has)-", one) and not named.search(one) and "row-editor" not in one]
    assert not found, found
    users = [f.name for f in JS_DIR.glob("*.js") if "has-row-editor" in f.read_text(encoding="utf-8")]
    assert users == ["row-edit.js"]
