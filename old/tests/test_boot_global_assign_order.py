"""A boot script's top-level `name.prop = ...` needs `name` defined earlier.

Why: `editorHandleInput.fenceOpens = ...` sat in editor-selection-bar.js, which
loads before the lazy editor.js that declares the function, so it threw a
ReferenceError at load (L-general-528, fixed in 33f4d1c56). Every call is
typeof-guarded, so nothing else noticed. Pure text lint, no clock.
"""

from __future__ import annotations

import re

from tests._app_js import INDEX_HTML, JS_DIR

ASSIGN = re.compile(r"^([A-Za-z_$][\w$]*)\.[\w$.]+\s*=[^=]", re.M)
BUILTIN = {"window", "document", "Object", "Array", "String", "Number", "Math", "JSON", "Date", "Element", "HTMLElement", "Node", "navigator", "location", "console", "Promise", "EventTarget", "Event", "module", "exports", "self", "globalThis", "Intl"}


def _defines(text: str, name: str) -> bool:
    n = re.escape(name)
    return bool(re.search(rf"^(?:async\s+)?(?:function\*?\s+{n}\b|(?:const|let|var|class)\s+{n}\b)", text, re.M))


def test_boot_global_assignments_follow_their_definition() -> None:
    html = INDEX_HTML.read_text(encoding="utf-8")
    boot = [m for m in re.findall(r'<script src="/js/([\w.-]+\.js)', html)]
    texts = {n: (JS_DIR / n).read_text(encoding="utf-8") for n in boot if (JS_DIR / n).exists()}
    allnames = {p.name: p.read_text(encoding="utf-8") for p in JS_DIR.glob("*.js")}
    bad = []
    for i, name in enumerate(boot):
        text = texts.get(name)
        if text is None:
            continue
        for ident in sorted({m.group(1) for m in ASSIGN.finditer(text)} - BUILTIN):
            if _defines(text, ident) or any(_defines(texts[b], ident) for b in boot[:i] if b in texts):
                continue
            later = [n for n, t in allnames.items() if _defines(t, ident)]
            if later:
                bad.append(f"{name}: `{ident}.x =` before its definition in {later}")
    assert not bad, "\n".join(bad)
