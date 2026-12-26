"""List function bodies over 150 lines in the board files: file, start line, lines, name (L-whiteboard-78)."""
import sys
sys.path.insert(0, ".")
from pathlib import Path
from tests._js_functions import function_spans
from tests._js_scope import is_wrapped
for f in sys.argv[1:] or ["whiteboard-pan.js", "whiteboard-pointer.js", "whiteboard-menus.js", "whiteboard-items.js", "whiteboard.js"]:
    t = Path("frontend/js", f).read_text()
    sp = function_spans(t)
    if is_wrapped(t) and sp:
        sp.remove(max(sp, key=lambda s: s[1] - s[0]))
    for s, e, n in sp:
        k = t.count("\n", s, e) + 1
        if k > 148:
            print(f, t.count("\n", 0, s) + 1, k, n)
