"""Source text: the origin check lives in clip.js's message handler, which only a browser sends; the function's text is run in node, and the handler is read to show it passes the claim through that function.

The clip window files a page under the address the browser says sent it (L-general-134).

`clip.js` took the `url` in the message payload as the page's address. `sourceUrl` keeps it only when its
origin is the message's `event.origin`; otherwise the sender's origin stands in. Run in node on the function's text.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "clip.js").read_text()
FN = "function sourceUrl(" + SRC.split("function sourceUrl(", 1)[1].split("\n  }\n", 1)[0] + "\n  }\n"


def _run(cases):
    js = FN + "\nconsole.log(JSON.stringify(" + json.dumps(cases) + ".map(([c, o]) => sourceUrl(c, o))));"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_a_claimed_address_must_match_the_senders_origin():
    got = _run([
        ["https://a.example/page?x=1", "https://a.example"],
        ["https://bank.example/login", "https://evil.example"],
        ["not a url", "https://a.example"],
        ["https://a.example/p", "null"],
        ["", "https://a.example"],
    ])
    assert got == ["https://a.example/page?x=1", "https://evil.example", "https://a.example", "", "https://a.example"]


def test_the_handler_runs_the_claim_through_it():
    assert "clip.url = sourceUrl(String(data.url || clip.url).slice(0, 2000), event.origin)" in SRC
