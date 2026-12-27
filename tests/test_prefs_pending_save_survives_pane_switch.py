"""A profile change waiting for its quiet save is not lost by switching panes.

Profile and General save themselves 700 ms after the last change
(`markPrefsDirty`, frontend/js/settings-panes.js). Opening any of the sections
that show those fields (`showSettingsSection`) runs `renderPrefs`, which asked
the server for the preferences and wrote them over the form. A change still
waiting for its save was overwritten by the old value, and then the timer saved
the form: the old value. Found by `scratchpad/ui-sweeps/deepflows.js`: switch
"Let Atlas read your name" on, go to General within the delay, reload, off.

The fields are written to the server before they are read back.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from tests._app_js import app_js_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _run(dirty: bool, in_flight: bool, asked: str = "") -> list[str]:
    source = app_js_text()
    match = re.search(r"^async function renderPrefs\(kept\) \{.*?^\}", source, re.S | re.M)
    assert match, "renderPrefs is gone"
    fills = re.search(r"^const PREFS_FILLS = \[.*?^\];", source, re.S | re.M)
    assert fills, "the field table moved"
    script = f"""
const order = [];
let prefsDirty = {str(dirty).lower()};
let prefsSaveInFlight = {'Promise.resolve().then(() => order.push("in flight settled"))' if in_flight else 'null'};
let prefsCache = null;
const element = () => new Proxy({{}}, {{ get: (t, k) => (k in t ? t[k] : undefined), set: (t, k, v) => {{ t[k] = v; return true; }} }});
const $ = () => element();
async function savePrefs(options) {{ order.push('save ' + JSON.stringify(options)); prefsDirty = false; loadPreferences.kept = null; }}
const loadPreferences = {{ kept: null }};
const apiJson = async () => {{ order.push('get'); return {{ profile_enabled: false }}; }};
const paintUserMarks = () => {{}};
const extraNoticeMount = () => {{}};
const afterCharacters = () => {{}};
const updateProfileCount = () => {{}};
const mountProfileLook = () => {{}};
const setOwnNameMarkStyle = () => {{}};
const SURFACES = {{ fill: () => {{}} }};
const markPrefsSaved = () => {{ prefsDirty = false; }};
{fills.group(0)}
{match.group(0)}
renderPrefs.ring = () => {{}};
renderPrefs.localeReads = () => {{}};
renderPrefs({asked}).then(() => process.stdout.write(JSON.stringify(order)));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_a_change_waiting_for_its_save_is_saved_before_the_fields_are_read_back():
    order = _run(dirty=True, in_flight=False)
    assert order[0].startswith("save"), order
    assert order.index("get") > 0


def test_with_nothing_waiting_there_is_just_the_read():
    assert _run(dirty=False, in_flight=False) == ["get"]


def test_a_save_already_on_its_way_is_still_waited_for():
    order = _run(dirty=False, in_flight=True)
    assert order == ["in flight settled", "get"]


def test_render_prefs_calls_no_name_nested_in_a_later_file():
    """`showCurrencyRates` lives inside a function in settings-controls.js; renderPrefs
    called it bare, threw, and every switch after it had no handler (deepflows, settings @390).
    The stub that stood in for it above is gone, so the run tests the real scope."""
    source = app_js_text()
    body = re.search(r"^async function renderPrefs\(kept\) \{.*?^\}", source, re.S | re.M).group(0)
    assert "showCurrencyRates(" not in body


def test_the_answer_asked_for_on_the_way_is_used_unless_a_save_came_after_it():
    ahead = "loadPreferences.kept = Promise.resolve({ profile_enabled: true })"
    assert _run(dirty=False, in_flight=False, asked=ahead) == []
    order = _run(dirty=True, in_flight=False, asked=ahead)
    assert order[0].startswith("save") and order[1:] == ["get"], order
    source = app_js_text()
    known = source[source.index("loadPreferences.known = (body) => {"):]
    assert known.split("\n", 2)[1].strip() == "loadPreferences.kept = null;", "every save of a preference passes here"
