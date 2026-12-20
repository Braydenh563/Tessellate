"""L-graph-101: one note added to a settled force map of 60 notes moved every other note (median
111 px, max 327 px at 1440x900), because the hold that keeps a map still for a few new notes
(perf 1031 GR5) only began at 200 notes. A person's map of 40 notes is as much theirs as one of
2,000, so the hold starts at a map big enough to have a shape. The rule is run in node.
"""
import json
import re

from tests.test_graph_label_clarity import CANVAS, _function, _run

CONSTS = "".join(re.search(rf"const {name} = [^;]+;", CANVAS).group(0) for name in ("GC_ADD_MAX", "GC_ADD_MIN_NOTES"))
HOLDS = CONSTS + "const gcForcesKey = () => 'same';" + _function(CANVAS, "gcAdditionHolds")


def _holds(count: int, added: int) -> object:
    script = f"""
      const prior = new Map(Array.from({{length: {count}}}, (_, i) => [i, {{x: i, y: i}}]));
      const nodes = Array.from({{length: {count + added}}}, (_, i) => ({{id: i}}));
      const held = gcAdditionHolds({{lastForces: 'same'}}, nodes, prior, null);
      console.log(JSON.stringify(held && held.length));
    """
    return _run(HOLDS + script)


def test_a_note_added_to_a_small_map_holds_the_notes_already_there() -> None:
    assert _holds(36, 1) == 36
    assert _holds(60, 3) == 60
    assert _holds(2000, 1) == 2000


def test_a_map_with_no_shape_yet_or_a_big_import_still_lays_out_afresh() -> None:
    assert _holds(5, 1) is None
    assert _holds(60, 9) is None
