"""Source text: read only to be run, never matched. L-general-4816: the constellation says what is in it.

The owner, 2026-12-23: it "still needs a bit of UI/UX design improvement". Looked at with 5, 40 and 500 notes: the line
under it was always the general one (said before a star was laid out), a new notebook's sky named nothing, a category of
150 looked like one of 24, stars and their rays crossed the names, and two rows of controls stood under a phone's.
"""

from __future__ import annotations

from tests import test_constellation_larger_1222 as larger

#: The same stage and the same need of node.
_run, pytestmark = larger._run, larger.pytestmark


def test_the_line_under_the_sky_reads_the_sky_that_is_up():
    out = _run(
        """
const caption = () => one("art-caption"); artRead = () => caption().textContent;
fill("Woven", 6, { days: 30, links: (i) => (i ? [i - 1] : [1]) }); await draw(body); out.linked = artRead();
groups = []; written = []; fill("Many", 24, { days: 30, count: 150 }); fill("Few", 3, { days: 30 }); await draw(body); out.dusty = artRead();
groups = []; written = []; fill("Old", 5, { days: 40 }); written.forEach((n) => (n.created_at = ago(90))); await draw(body); out.plain = artRead();
""".replace("artRead = ", "const artRead = ")
    )
    assert out["linked"].startswith("A line is a link.")
    assert "Dust is older notes." in out["dusty"]
    assert out["plain"] == "Press a star for its note, a category to look closer."


def test_a_category_is_as_dusty_as_the_notes_it_did_not_send():
    out = _run(
        """
const { layout, CATEGORIES } = dashArtStill.sky; const p = { TWO_PI: Math.PI * 2, random: (a, b) => (b === undefined ? (a ?? 1) * Math.random() : a + (b - a) * Math.random()) };
fill("Many", 24, { count: 150 }); fill("All", 24); fill("Most", 24, { count: 9000 });
const { clusters } = layout(p, groups.map((g) => ({ ...g, hue: 10, notes: written.filter((n) => n.category === g.name) })), 700, 280);
out.dust = Object.fromEntries(clusters.map((c) => [c.name, c.dust]));
"""
    )
    assert out["dust"]["Many"] == 126 and out["dust"]["All"] == 0
    assert 126 < out["dust"]["Most"] <= 300, "a haze, not nine thousand points"


def test_no_star_its_drift_or_its_rays_cross_the_name_and_crowded_stars_are_small():
    out = _run(
        """
const { layout } = dashArtStill.sky; const p = { TWO_PI: Math.PI * 2, random: (a, b) => (b === undefined ? (a ?? 1) * Math.random() : a + (b - a) * Math.random()) };
for (const cat of ["A", "B", "C", "D", "E", "F", "G", "H"]) fill(cat, 24, { days: 1 });
const g = groups.map((x) => ({ ...x, hue: 10, notes: written.filter((n) => n.category === x.name) }));
out.low = 0; out.big = {}; out.reach = {};
for (const [name, w] of [["wide", 1200], ["phone", 336]]) for (let i = 0; i < 20; i++) {
  const { clusters, stars } = layout(p, g, w, 280); const of = Object.fromEntries(clusters.map((c) => [c.name, c]));
  for (const s of stars) { const c = of[s.cat]; if (s.baseY > c.y) out.low = Math.max(out.low, s.baseY + s.amp + (s.fresh ? s.ray : s.size / 2) - (c.y + c.ry + 6)); }
  out.big[name] = Math.max(out.big[name] || 0, ...stars.map((s) => s.size)); out.reach[name] = Math.max(out.reach[name] || 0, ...stars.map((s) => s.size * s.halo));
}
"""
    )
    assert out["low"] <= 0.01
    assert out["big"]["phone"] < out["big"]["wide"], "a phone's cell has less room for each star"
    assert out["reach"]["phone"] < 14, "a star's light ends about where the next star begins"


def test_a_new_notebooks_stars_are_named_and_a_full_ones_are_not():
    out = _run(
        """
const said = () => { const words = []; const make = document.createElement; document.createElement = (t) => { const el = make(t); const get = el.getContext; if (get) el.getContext = (...a) => { const c = get.call(el, ...a); const f = c.fillText; return new Proxy(c, { get: (o, k) => (k === "fillText" ? (w, ...r) => { words.push(w); return f?.call(o, w, ...r); } : o[k]), set: (o, k, v) => ((o[k] = v), true) }); }; return el; }; return words; };
const words = said();
fill("New", 5, { days: 9 }); await draw(body); out.few = written.filter((n) => words.includes(n.title)).length;
groups = []; written = []; words.length = 0; fill("Full", 24, { days: 9 }); fill("Other", 9); await draw(body); out.many = written.filter((n) => words.includes(n.title)).length;
art().focus("Other"); run(400); out.near = written.filter((n) => n.category === "Other" && words.includes(n.title)).length;
"""
    )
    assert out["few"] >= 3 and out["many"] == 0
    assert out["near"] >= 1, "a category looked at names its notes"
