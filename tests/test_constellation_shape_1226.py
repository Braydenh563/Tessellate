"""Source text: read only to be run, never matched. L-ui-modernisation-6600: where the constellation's stars stand.

Looked at with 3, 40, 250 and 2,000 notes: every category was the same oval of even dots in a grid, one note more
reshuffled the whole sky, a phone's sky of twelve had an empty row, a long name was cut by the edge, and a star's
brightness meant nothing. Now a category stands where its name puts it and has its own shape, a star its own place,
and brighter is newer. The real files run over the stand-in canvas of test_constellation_live_1222.py.
"""

from __future__ import annotations

from tests import test_constellation_larger_1222 as larger

_run, pytestmark = larger._run, larger.pytestmark

SKY = """
const { layout, artBright } = dashArtStill.sky;
const sky = (w = 700, h = 280, roll = 0) => layout(groups.map((g) => ({ ...g, hue: 10, notes: written.filter((n) => n.category === g.name) })), w, h, roll);
const NAMES = ["Garden", "Work", "Family", "Recipes", "Reading", "Travel", "Health", "Ideas", "Money", "Music practice", "Home repairs", "Research and long reading lists"];
"""


def test_a_note_more_leaves_the_sky_where_it_was():
    """The places were thrown from the counts, so writing one note moved every star in the notebook."""
    out = _run(
        SKY
        + """
for (const name of NAMES.slice(0, 8)) fill(name, 12, { days: 9 });
const was = sky(); groups[0].count += 1; written.unshift({ ...written[0], id: 999, title: "New", links: [] });
const now = sky(); const of = new Map(was.stars.map((s) => [s.note.id, s]));
out.names = Math.max(...now.clusters.map((c, i) => Math.hypot(c.x - was.clusters[i].x, c.y - was.clusters[i].y)));
const far = now.stars.filter((s) => of.has(s.note.id)).map((s) => [s.cat, Math.hypot(s.baseX - of.get(s.note.id).baseX, s.baseY - of.get(s.note.id).baseY)]);
out.others = Math.max(...far.filter(([cat]) => cat !== "Garden").map(([, d]) => d));
const rolled = sky(700, 280, 1); const before = (c) => was.clusters.find((o) => o.name === c.name);
out.rolled = Math.max(...rolled.clusters.map((c) => Math.hypot(c.x - before(c).x, c.y - before(c).y)));
"""
    )
    assert out["names"] < 12, "no category goes to another place"
    assert out["others"] < 20, "and the other categories' stars hardly move"
    assert out["rolled"] > 60, "Regenerate is still another sky"


def test_no_row_of_the_sky_is_empty_and_no_name_leaves_its_cell():
    out = _run(
        SKY
        + """
out.empty = []; out.outside = 0;
for (const [w, h] of [[336, 280], [364, 450], [676, 280], [1070, 505]]) for (let n = 2; n <= 12; n++) {
  groups = []; written = []; for (const name of NAMES.slice(0, n)) fill(name, 9, { days: 9 });
  const { clusters } = sky(w, h); const low = Math.max(...clusters.map((c) => c.y + c.ry));
  if (low < h * 0.62) out.empty.push([w, h, n]);
  for (const c of clusters) out.outside = Math.max(out.outside, -c.left, c.right - w, c.room - (c.right - c.left));
}
"""
    )
    assert out["empty"] == [], "twelve on a phone were five rows of three, the last with nothing in it"
    assert out["outside"] <= 0.01


def test_a_category_is_a_shape_of_its_own_with_its_longest_notes_along_it():
    out = _run(
        SKY
        + """
for (const name of NAMES.slice(0, 6)) fill(name, 24, { days: 9 });
const { clusters, stars } = sky(1070, 505);
out.shapes = new Set(clusters.map((c) => c.spine.map(({ y }) => y.toFixed(2)).join())).size;
const of = (c, main) => stars.filter((s) => s.cat === c.name && (s.step !== undefined) === main);
out.wide = clusters.map((c) => {
  const xs = of(c, true).map((s) => s.baseX);
  return [xs.length, (Math.max(...xs) - Math.min(...xs)) / (c.rx * 2)];
});
out.long = clusters.every((c) => {
  const least = Math.min(...of(c, true).map((s) => s.note.length));
  return of(c, false).every((s) => s.note.length <= least);
});
"""
    )
    assert out["shapes"] == 6
    assert all(count == 7 and across > 0.45 for count, across in out["wide"]), "the figure crosses its category"
    assert out["long"], "through the longest notes"


def test_brighter_is_newer_and_an_old_star_is_drawn_without_its_light():
    out = _run(
        SKY
        + """
const at = (days) => artBright({ created_at: ago(days) }, NOW);
out.at = [0, 7, 45, 200, 2000].map(at); out.then = artBright({ created_at: ago(400) }, NOW - 399 * DAYS);
fill("Garden", 9, { days: 60 }); fill("Work", 9, { days: 60 });
out.stars = sky().stars.filter((s) => s.cat === "Work").map((s) => s.bright);
"""
    )
    assert out["at"] == sorted(out["at"], reverse=True) and out["at"][0] == 1 and out["at"][2] < 0.65 and out["at"][4] < 0.1
    assert out["then"] == 1, "on a past day, what was new then"
    assert out["stars"] == sorted(out["stars"], reverse=True)
