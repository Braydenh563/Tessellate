"""Source text: the Library list is read from the bundle table to ask the route for exactly the files the page asks for (L-general-143: one request)."""

import re
import subprocess

from tessellate.api.app import FRONTEND_DIR
from tests._app_js import lazy_modules_source


def _library_files():
    block = lazy_modules_source().split("  library: [", 1)[1].split("],", 1)[0]
    return [f[4:] for f in re.findall(r'"(/js/[^"]+)"', block)]


def test_the_bundle_is_the_files_in_order_and_parses(client, tmp_path):
    names = _library_files()
    assert len(names) > 60
    res = client.get("/bundle.js", params={"f": ",".join(names)})
    assert res.status_code == 200 and "immutable" in res.headers["cache-control"]
    out = tmp_path / "b.js"
    out.write_bytes(res.content)
    assert subprocess.run(["node", "--check", str(out)], capture_output=True).returncode == 0
    solo = client.get("/js/" + names[0]).text
    assert res.text.startswith(solo[:200])


def test_only_real_js_names_are_read(client):
    for bad in ["", "../app.py", "a/b.js", "nope-missing.js", "app.js,../x.js"]:
        assert client.get("/bundle.js", params={"f": bad}).status_code in (400, 404)
    assert (FRONTEND_DIR / "js" / "app.js").is_file()


def test_the_focus_warm_and_composer_grammar_wait_for_a_link_that_can_take_them():
    from tests._app_js import frontend_text

    editor = frontend_text("editor.js")
    assert "function editorHeavyOk()" in editor and "saveData" in editor and "pointer: coarse" in editor
    assert "editorHeavyOk() && document.activeElement === el" in editor
    assert "!editorHeavyOk()) return;" in frontend_text("composer-lint.js")
