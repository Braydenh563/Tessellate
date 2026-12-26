"""Source text: read only to be run, never matched. The constellation is read: a star pressed, one found by name, and what is new in words.

L-ui-modernisation-6600: a pressed star closed the sky and left for Notes, nothing found a note by name, a past day
counted only the stars drawn, and the week's notes were glints nothing named. The real files run over the stand-in
canvas of test_constellation_live_1222.py.
"""

from __future__ import annotations

import json
import shutil

import pytest

from tests.test_constellation_larger_1222 import UP, _run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: The larger view up, with a note's text to answer with and the keys a person has.
READ = (
    """
globalThis.stripFrontmatter ??= (t) => t; globalThis.plainText ??= (t) => t;
globalThis.wikiLinks ??= { words: (t) => t }; globalThis.renderMarkdown = (el, t) => { el.said = t; };
"""
    + UP.replace("await enlarge();", "await enlarge(); const list = all.filter((x) => x.type === 'search').at(-1);")
    + """
const panel = one("art-read"); const title = () => one("art-read-title").textContent;
panel.contains = () => false; one("art-find").contains = (x) => x === list; document.activeElement = holder;
const escape = () => keys.slice().reverse().forEach((f) => f({ key: "Escape", preventDefault() {}, stopImmediatePropagation() {} }));
const find = (words) => { list.value = words; list.fire("input"); };
"""
)


def test_the_arrow_keys_read_on_from_star_to_star_and_the_sky_stays():
    out = _run(
        READ
        + """
key("ArrowRight"); key("Enter"); out.read = title(); out.shown = !panel.hidden;
const seen = [out.read]; for (let i = 0; i < 6; i++) { key("ArrowRight"); seen.push(title()); } out.all = new Set(seen).size; out.round = seen[6] === seen[0];
key("ArrowLeft"); out.back = title() === seen[5]; out.sky = sheet.open; out.left = out.opened ?? null;
""",
        view=True,
    )
    assert out["shown"] and out["all"] == 6 and out["round"] and out["back"], "every note there is, and round again"
    assert out["sky"] and out["left"] is None, "reading does not leave the sky"


def test_escape_goes_back_one_step_at_a_time():
    out = _run(
        READ
        + """
key("ArrowRight"); key("Enter"); find("work"); document.activeElement = list;
const at = () => [Boolean(list.value), !panel.hidden]; out.steps = [at()];
for (let i = 0; i < 2; i++) { escape(); out.steps.push(at()); } out.open = sheet.open;
""",
        view=True,
    )
    assert out["steps"] == [[True, True], [False, True], [False, False]], "the search, then the note"
    assert out["open"]


def test_a_note_is_found_by_name_and_enter_reads_the_next_of_them():
    out = _run(
        READ
        + """
const said = () => one("art-found").textContent; const enter = (shiftKey = false) => { list.fire("keydown", { key: "Enter", shiftKey, preventDefault() {} }); return title(); };
find("WORK 3"); out.one = [said(), enter(), enter()]; find("work"); out.many = said(); out.next = enter() !== enter();
find("nowhere"); out.none = [said(), one("art-none").hidden]; find(""); out.clear = [said(), one("art-none").hidden];
""",
        view=True,
    )
    assert out["one"] == ["1", "Work 3", "Work 3"]
    assert out["many"] == "5" and out["next"]
    assert out["none"] == ["None", False], "and a way to look in every note"
    assert out["clear"] == ["", True]


def test_the_sky_opens_again_where_a_note_was_opened_from_it():
    out = _run(
        READ
        + """
key("ArrowRight"); key("ArrowRight"); key("Enter"); out.was = title(); key("Enter"); out.shut = !sheet.open;
await enlarge(); out.again = title(); out.up = !one("art-read").hidden;
sheet.close(); await enlarge(); out.fresh = one("art-read").hidden;
""",
        view=True,
    )
    assert out["shut"] and out["up"] and out["again"] == out["was"]
    assert out["fresh"], "once: closed by hand, it opens as it always does"


def test_a_past_day_counts_every_note_there_was_not_only_the_stars():
    out = _run(
        """
const quarters = (n, days) => Array.from({ length: n }, (_, i) => [Math.floor((NOW - (days - i * days / n) * DAYS) / 900000), 10]);
fill("Work", 24, { days: 1, count: 600 }); fill("Home", 2);
await draw(body); const answers = { Work: quarters(60, 600), Home: [[Math.floor((NOW - 30 * DAYS) / 900000), 1], [Math.floor(NOW / 900000), 1]] };
const make = document.createElement; const large = { clientWidth: 1200, clientHeight: 600 };
document.createElement = (t) => Object.assign(make(t), { replaceWith() {} }, t === "div" ? large : {});
globalThis.made = answers; await enlarge(); for (let i = 0; i < 20; i++) await null;
const range = all.filter((x) => x.type === "range").at(-1); const said = () => all.filter((x) => /art-time-said/.test(x.className)).at(-1).textContent;
out.today = said(); out.days = range.max; range.value = 300; range.fire("input"); out.half = said();
""",
        view=True,
        asks="/insights/sky/made",
    )
    assert out["today"].endswith("602 notes in the sky")
    assert out["days"] == 600, "from the notebook's first note, not the first star's"
    assert "at least" not in out["half"] and 290 <= int(out["half"].split(": ")[1].split()[0]) <= 320


@pytest.mark.parametrize(
    ("days", "says"),
    [([1, 1, 1], "3 new this week, most in Work. Newest star: "), ([0, 0, 0], "Nothing new this week. Newest star: ")],
)
def test_the_card_says_what_is_new_and_names_the_newest(days, says):
    out = _run(
        f"""
const perDay = [4, 4, 4, 4, 0, 0, 0, 0].concat({json.dumps(days)}); fill("Work", 4, {{ days: 1 }}); fill("Home", 3);
fetchDashStats = async () => ({{ total_entries: 7, categories: groups, per_day: perDay }});
await draw(body); const line = one("art-now"); out.says = line.children[0]; out.newest = line.children[1].textContent;
"""
    )
    assert out == {"says": says, "newest": "Work 0"}


def test_most_of_the_week_is_said_of_all_its_notes_not_only_the_stars():
    out = _run(
        """
fill("Work", 1); fill("Home", 3);
fetchDashStats = async () => ({ total_entries: 14, categories: groups, per_day: [0, 0, 0, 0, 0, 0, 11] });
await draw(body); out.says = one("art-now").children[0];
"""
    )
    assert out["says"] == "11 new this week. Newest star: ", "ten of them are private: one star is not most of the week"


def test_a_linked_note_that_was_not_written_yet_is_not_offered_and_the_keys_stay_in_the_sky():
    out = _run(
        READ
        + """
const names = () => one("art-read-links").children.map((b) => b.textContent); let homes = 0; holder.focus = () => { homes += 1; };
find("work 4"); list.fire("keydown", { key: "Enter", preventDefault() {} }); find(""); out.today = names();
one("art-read-links").contains = (x) => x === "linked"; document.activeElement = "linked"; slide(16); out.then = names(); out.homes = homes; out.read = title();
""",
        view=True,
    )
    assert out["today"] == ["Work 0"] and out["then"] == []
    assert out["homes"] == 1, "the button that had the focus is gone: the sky has it"
    assert out["read"] == "Work 4"


def test_space_looks_closer_at_the_note_being_read_and_the_arrows_keep_to_the_search():
    out = _run(
        READ
        + """
find("home"); key("ArrowRight"); key("Enter"); const seen = [title()]; key("ArrowRight"); seen.push(title()); find(""); out.seen = seen;
key(" "); out.cat = all.filter((x) => x.tag === "select").at(-1).value;
""",
        view=True,
    )
    assert out == {"seen": ["Home 0", "Home 0"], "cat": "Home"}


def test_a_glint_of_a_past_week_stays_clear_of_the_name_under_it():
    out = _run(
        """
const c = { name: "A", x: 100, y: 100, rx: 60, ry: 30 }; const far = { note: { created_at: ago(40) }, fresh: 0, ray: 20, clear: 4 };
const days = dashArtStill.view.days([far], () => {}); days.at = NOW - 39 * DAYS; days.shine([far]); out.past = [far.fresh, far.ray];
fill("Work", 24, { days: 20 }); fill("Home", 24, { days: 20 }); const all24 = await draw(body);
out.room = all24.every((s) => s.clear >= s.size / 2);
""",
        view=True,
    )
    assert out == {"past": [1, 4], "room": True}
