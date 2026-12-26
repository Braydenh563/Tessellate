"""Source text: the console listener lives in a string inside the sandbox page,
so the rewrite is checked on that string and then run under node."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

PAGE = pathlib.Path(__file__).resolve().parents[1] / "src/tessellate/api/run_sandbox_assets/sandbox_page.html"


def _rewrite_regex():
    m = re.search(r'"var q=String\(m\.source\)\.replace\((/.*?/g),\'([^\']*)\'\);"', PAGE.read_text())
    assert m, "the console rewrites a line's let and const to var"
    return m.group(1).replace("\\\\", "\\"), m.group(2)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_const_and_let_survive_to_the_next_line():
    rx, rep = _rewrite_regex()
    js = f"""
const q=(s)=>s.replace({rx},'{rep}');
const lines=['const z=5','let w=2; z*w','z*2','w+1'];
const out=[];for(const l of lines){{out.push((0,eval)(q(l)));}}
console.log(JSON.stringify(out));
"""
    got = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(got) == [None, 10, 10, 3]
