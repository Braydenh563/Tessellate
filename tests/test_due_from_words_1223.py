"""L-timeline-3163: More options showed "in 2 minutes" in When while the words
under it read tomorrow at 9, which is what Add saved. The function runs in node."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_when_follows_the_words_until_it_is_set_by_hand():
    js = frontend_text("js/quickadd-edit.js")
    fn = re.search(r"^ *function reminderDueFromWords\(slots\) \{.*?^ *\}\n", js, re.S | re.M).group(0)
    script = (
        "const form={dataset:{}}; let due='now';"
        "const $=()=>form, presetDate={time:()=>'09:00'}, defaultDueValue=()=>'now',"
        " setDue=(v)=>{due=v}, toLocalInputValue=(iso)=>iso.slice(0,16);"
        + fn
        + "const seen=[]; const read=(s)=>{reminderDueFromWords(s); seen.push(due)};"
        "read({}); read({due:new Date('2023-11-15T09:00:00Z')}); read({date:'2023-11-20'}); read({});"
        "form.dataset.dueByHand='1'; read({date:'2023-11-20'}); console.log(JSON.stringify(seen));"
    )
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == ["now", "2023-11-15T09:00", "2023-11-20T09:00", "now", "now"]
    assert "dueFromWords: reminderDueFromWords" in js
    assert "quickAddAttach.edit?.dueFromWords(slots)" in frontend_text("js/quickadd.js")
