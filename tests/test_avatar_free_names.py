"""Source text: a name used before it is declared fails only in the browser's shared global scope, which pytest cannot run; the check is declarations and load order in the files.

The companion's files share one namespace (`AvatarKit`), so a constant a file
uses must be declared there or pulled from it. A file that reads
`NMB_COVERS_MAX_MS` without the pull throws on its first call, and its sibling
that sets `nmb.measure.x` before `nmb.measure` exists throws at load (both on
the merged head, caught by a drive of the viewer)."""
import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
FILES = sorted(JS.glob("avatars*.js"))


def _code(path):
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(re.sub(r"^\s*//.*$", "", line) for line in text.split("\n"))


def test_a_shared_constant_is_declared_or_pulled_in_the_file_that_uses_it():
    bad = {}
    for path in FILES:
        code = _code(path)
        used = set(re.findall(r"(?<![\w.$`'\"-])(NMB_[A-Z_]+|NAME_MARK_BUDDY_[A-Z_]+)\b(?![`'\"])", code))
        have = set(re.findall(r"\b(NMB_[A-Z_]+|NAME_MARK_BUDDY_[A-Z_]+)\s*=(?!=)", code))
        for body in re.findall(r"(?:const|let)\s*\{([^}]*)\}\s*=", code):
            have |= set(re.findall(r"\b(?:NMB_[A-Z_]+|NAME_MARK_BUDDY_[A-Z_]+)\b", body))
        missing = used - have
        if missing:
            bad[path.name] = sorted(missing)
    assert not bad, f"used without a declaration or a pull from AvatarKit: {bad}"


def test_nothing_writes_into_nmb_measure_before_shape_creates_it():
    # lazy-entries order is the load order, which is not alphabetical
    order = re.findall(r'"/js/(avatars[\w-]*\.js)"', (JS / "lazy-entries.js").read_text(encoding="utf-8"))
    pos = {n: i for i, n in enumerate(order)}
    shape = pos["avatars-shape.js"]
    early = [p.name for p in FILES if pos.get(p.name, 10**6) < shape and re.search(r"\bnmb\.measure\.\w+\s*=", _code(p))]
    assert not early, f"{early} write nmb.measure.x before avatars-shape.js creates nmb.measure"


def test_a_name_graph_js_reads_at_load_is_declared_no_later_than_graph_js():
    """`wireMinimapFold()` runs as graph.js loads, so the key it reads cannot
    live in graph-minimap.js, which loads after it (a pageerror on every open of
    the graph, found by driving the Documents tab on the merged head)."""
    graph = (JS / "graph.js").read_text(encoding="utf-8")
    later = (JS / "graph-minimap.js").read_text(encoding="utf-8")
    assert "const GRAPH_MINIMAP_FOLD_KEY" in graph
    assert "const GRAPH_MINIMAP_FOLD_KEY" not in later
