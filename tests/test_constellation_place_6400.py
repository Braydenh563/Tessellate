"""Source text: read only to be run, never matched. L-ui-modernisation-6400 to 6402: the constellation's place, its
larger view's names, and its card on a phone.

The categories stood in an even grid in a thrown order whatever they shared, the one with the most notes was the
smallest knot of stars, the ground was navy, and a new note was a star glint. Now those that share more links stand
nearer and a category goes as far as it has notes. The real files run over the stand-in canvas of
test_constellation_live_1222.py.
"""

from __future__ import annotations

from tests import test_constellation_larger_1222 as larger

_run, pytestmark = larger._run, larger.pytestmark

SKY = """
const { layout } = dashArtStill.sky;
const NAMES = ["Work", "Travel", "Reading", "Cooking", "Health", "Home", "Ideas"]; const COUNTS = [17, 12, 11, 10, 9, 9, 7];
const SHARED = [["Cooking", "Travel", 2], ["Health", "Reading", 1], ["Ideas", "Reading", 2], ["Ideas", "Travel", 1],
  ["Ideas", "Cooking", 1], ["Ideas", "Work", 1], ["Reading", "Work", 1], ["Home", "Ideas", 1]];
let shares = SHARED;
const between = (name) => Object.fromEntries(shares.filter((s) => s.includes(name)).map(([a, b, n]) => [a === name ? b : a, n]));
const sky = (w, h, roll) => layout(groups.map((g) => ({ ...g, hue: 10, between: between(g.name), notes: written.filter((n) => n.category === g.name) })),
  w, h, roll);
const rank = (v) => { const s = [...v].sort((a, b) => a - b); return v.map((x) => (s.indexOf(x) + s.lastIndexOf(x)) / 2); };
const mean = (v) => v.reduce((x, y) => x + y, 0) / v.length;
const corr = (a, b) => {
  const [p, q] = [mean(a), mean(b)]; let [n, x, y] = [0, 0, 0];
  a.forEach((v, i) => { n += (v - p) * (b[i] - q); x += (v - p) ** 2; y += (b[i] - q) ** 2; });
  return n / Math.sqrt(x * y);
};
const near = ({ clusters }) => {
  const L = [], D = [];
  clusters.forEach((a, i) => clusters.slice(i + 1).forEach((b) => { L.push(between(a.name)[b.name] || 0); D.push(-Math.hypot(a.x - b.x, a.y - b.y)); }));
  return corr(rank(L), rank(D));
};
NAMES.forEach((name, i) => fill(name, COUNTS[i], { days: 30, links: (k) => (k ? [k - 1] : [1]) }));
"""


def test_categories_that_share_more_links_stand_nearer():
    out = _run(SKY + "out.near = [[640, 280], [336, 280], [1284, 553], [362, 485]].flatMap(([w, h]) => [0, 1, 2, 3, 4, 5].map((roll) => near(sky(w, h, roll))));")
    assert min(out["near"]) > 0.55 and sum(out["near"]) / len(out["near"]) > 0.6, "it was -0.43 to 0.55 on a thrown grid"


def test_one_more_link_between_two_that_lead_already_moves_no_category_and_regenerate_does():
    out = _run(
        SKY
        + """
const at = (s) => new Map(s.clusters.map((c) => [c.name, c])); const was = at(sky(640, 280, 0));
const gone = (now) => Math.max(...[...at(now)].map(([name, c]) => Math.hypot(c.x - was.get(name).x, c.y - was.get(name).y)));
shares = SHARED.map(([a, b, n]) => [a, b, n > 1 ? n + 1 : n]); out.more = gone(sky(640, 280, 0));
shares = SHARED; out.rolled = [1, 2, 3, 4].map((roll) => gone(sky(640, 280, roll)));
"""
    )
    assert out["more"] < 20, "what counts is which pairs share more than which"
    assert max(out["rolled"]) > 100, "Regenerate is still another sky"


def test_a_category_goes_as_far_as_it_has_notes():
    """Links drew the category with the most notes into the smallest knot of stars."""
    out = _run(
        SKY
        + """
const spread = (v) => Math.sqrt(mean(v.map((x) => (x - mean(v)) ** 2)));
const wide = (stars) => spread(stars.map((s) => s.baseX)) * spread(stars.map((s) => s.baseY));
out.rho = [0, 1, 2, 3].map((roll) => { const { stars } = sky(1284, 553, roll);
  return corr(rank(COUNTS), rank(NAMES.map((name) => wide(stars.filter((s) => s.cat === name))))); });
const { clusters } = sky(1284, 553, 0); const size = new Map(clusters.map((c) => [c.name, c.rx * c.ry]));
out.area = NAMES.map((name) => size.get(name));
"""
    )
    assert min(out["rho"]) > 0.5
    assert out["area"] == sorted(out["area"], reverse=True)


def test_the_most_linked_and_the_newest_are_named_with_nobody_pointing():
    out = _run(
        """
fill("Work", 20, { days: 30, links: (i) => (i === 9 ? [0, 1, 2, 3, 4] : [9]) }); fill("Home", 20, { days: 30 }); fill("New", 6, { days: 2 });
const stars = await draw(body); const said = dashArtStill.read.resting(stars).map(({ star }) => star.note.title);
out.first = said.slice(0, 6); out.lead = said.indexOf("Work 9"); out.many = said.length;
""",
        view=True,
    )
    assert set(out["first"]) == {"Work 0", "Home 0", "New 0", "New 1", "New 2", "New 3"}, "this week's"
    assert out["lead"] == 6, "then each category's most linked"
    assert out["many"] >= 15


def test_a_full_sky_still_names_its_newest_over_small_stars_and_never_over_a_big_one():
    """Two thousand notes had one name at rest: no side of any star was clear of every other."""
    out = _run(
        """
const { artNames } = dashArtStill.sky; const words = [];
const make = document.createElement;
document.createElement = (t) => {
  const el = make(t); const get = el.getContext;
  el.getContext = (...a) => Object.assign(get.call(el, ...a), { fillText: (w) => (el.said = w) }); return el;
};
const star = (x, y, drawSize, title) => ({ x, y, drawSize, size: drawSize, vis: 1, lit: 1, hue: 10, note: title ? { title } : { title: "x" } });
const camera = { sx: (x) => x, sy: (y) => y, zoom: () => 1, focused: null };
const named = (size, over) => {
  const lead = star(200, 200, 6, "Newest"); const crowd = [];
  for (let x = 100; x <= 300; x += 9) for (let y = 160; y <= 240; y += 9) if (Math.hypot(x - 200, y - 200) > 12) crowd.push(star(x, y, size));
  words.length = 0;
  const ctx = new Proxy({}, { get: (o, k) => (k === "drawImage" ? (im) => words.push(im.said) : o[k] ?? (() => {})), set: (o, k, v) => ((o[k] = v), true) });
  const ink = { rim: "#fff", dark: false, font: "x", scale: 1 };
  artNames(ctx, { stars: [lead, ...crowd], clusters: [], camera, held: null, width: 400, height: 400, strength: 1, ink }, [{ star: lead, part: 1, over }]);
  return words.length;
};
out.plain = named(3, false); out.over = named(3, true); out.big = named(8, true);
"""
    )
    assert out == {"plain": 0, "over": 1, "big": 0}


def test_on_a_phone_the_card_says_its_news_and_what_a_tap_does_in_two_short_lines():
    out = _run(
        """
globalThis.matchMedia = () => ({ matches: true }); fill("Work", 6, { days: 2 });
fetchDashStats = async () => ({ total_entries: 6, categories: groups, per_day: [0, 0, 0, 0, 6, 0, 0] }); await draw(body);
out.caption = one("art-caption").textContent; out.now = one("art-now").children.map((c) => c.textContent ?? c);
globalThis.matchMedia = () => ({ matches: false }); wide += 40; sized();
out.turned = one("art-now").children.map((c) => c.textContent ?? c);
"""
    )
    assert out["caption"] == "Tap to name a star."
    assert out["now"] == ["6 new this week"], "the words are the way to the newest"
    assert out["turned"][0] == "6 new this week, most in Work. Newest star: ", "and are said again when the phone is turned"
