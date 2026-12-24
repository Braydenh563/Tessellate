"""Audit b3 (2026-12-22): a note added while Tree was showing left Force in Tree's three columns,
kept and saved; and Force, Tree, Force threw every note a median 423 units. Force's own spots are
kept while another layout or shape is drawn and returned to. The rule is run in node."""

from tests.test_graph_label_clarity import CANVAS, _function, _run

SETUP = """
  const gcForcesKey = (s) => s.forces;
  const gcShape = (s) => s.shape;
  const gcCachedPositions = (s) => s.cache || null;
""" + _function(CANVAS, "gcForceReturn") + _function(CANVAS, "gcAtAim")


def _return(body: str) -> object:
    return _run(SETUP + """
      const spots = new Map([[1, {x: 10, y: 20}], [2, {x: 30, y: 40}]]);
      const s = {layoutKind: 'force', forces: 'a', shape: 'organic', lastForces: 'a'};
    """ + body)


def test_force_comes_back_to_the_spots_it_left() -> None:
    out = _return("""
      s.drawn = {kind: 'force', shape: 'organic'};
      s.layoutKind = 'tree';
      const leaving = gcForceReturn(s, spots);
      s.drawn = {kind: 'tree', shape: null};
      s.layoutKind = 'force';
      console.log(JSON.stringify([leaving, gcForceReturn(s, new Map([[1, {x: 999, y: 0}]])).at]));
    """)
    assert out == [None, {"1": {"x": 10, "y": 20}, "2": {"x": 30, "y": 40}}]


def test_nothing_kept_means_lay_out_afresh_never_from_the_tree() -> None:
    assert _return("""
      s.drawn = {kind: 'tree', shape: null};
      console.log(JSON.stringify(gcForceReturn(s, spots)));
    """) == {"at": None}


def test_an_ordinary_force_redraw_is_left_alone() -> None:
    assert _return("""
      s.drawn = {kind: 'force', shape: 'organic'};
      console.log(JSON.stringify(gcForceReturn(s, spots)));
    """) is None


def test_a_tick_that_repeats_the_target_does_not_cut_a_glide() -> None:
    assert _run(SETUP + """
      const s = {nodes: [{x: 0, y: 0, _toX: 10, _toY: 10}]};
      console.log(JSON.stringify([gcAtAim(s, [10.4, 9.8], 1), gcAtAim(s, [40, 9.8], 1)]));
    """) == [True, False]


def test_the_corner_map_is_painted_again_when_a_layout_glide_ends() -> None:
    assert "graphMinimapQueuePaint" in _function(CANVAS, "gcGlideStep")
