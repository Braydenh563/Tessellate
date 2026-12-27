"""Every bg-art.js name a sibling style file calls reaches it through the kit
(L-ui-modernisation-307). The owner's log: "Background preview failed:
ReferenceError: bgMyceliumColony is not defined": bg-art-webs.js called a
function that stayed private inside bg-art.js's wrapper."""

import re

from tests._app_js import JS_DIR


def _js(name):
    return (JS_DIR / name).read_text(encoding="utf-8")


def _kit_names():
    art = _js("bg-art.js")
    return art, set(re.findall(r"\w+", re.search(r"Object\.assign\(kit, \{([^}]*)\}", art).group(1)))


def test_each_sibling_reads_what_it_calls_from_the_kit():
    art, exported = _kit_names()
    private = set(re.findall(r"function (bg\w+)", art)) | set(re.findall(r"(?:const|let) (BG_\w+)", art))
    for name in ("bg-art-microbes.js", "bg-art-webs.js", "bg-art-nature.js", "bg-art-ground.js"):
        sib = _js(name)
        own = set(re.findall(r"function (\w+)", sib)) | set(re.findall(r"(?:const|let|var) (\w+)", sib))
        taken = set(re.findall(r"\w+", re.search(r"const \{([^}]*)\} = kit;", sib).group(1)))
        called = {n for n in private - own if re.search(r"\b" + n + r"\b", sib)}
        assert called <= taken, f"{name} calls {sorted(called - taken)} without taking it from the kit"
        assert taken <= exported, f"{name} takes {sorted(taken - exported)} that bg-art.js never puts on the kit"
