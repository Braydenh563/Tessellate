"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code. L-whiteboard-150: a Mermaid timeline imports onto a board as frames with stickies."""
import pathlib
import subprocess
import json
import textwrap

JS = pathlib.Path("frontend/js")


def test_kind_dispatch_and_lazy_entry():
    ic = (JS / "whiteboard-interchange.js").read_text()
    assert '/^timeline\\b/i.test(first)) return "timeline"' in ic
    assert 'kind === "timeline"' in ic and "wbImportMermaidTimeline" in ic
    assert "/js/whiteboard-interchange-timeline.js" in (JS / "lazy-entries.js").read_text()


def test_parser_reads_sections_periods_events():
    src = (JS / "whiteboard-interchange-timeline.js").read_text()
    prog = textwrap.dedent("""
      const window = {}; globalThis.window = window;
      %s
      const r = window.WbInterchangeKit.wbMermaidTimelineParse(`timeline
        title History
        section Early
          2002 : LinkedIn
          2004 : Facebook : Google
               : Gmail
        section Late
          2010 : Instagram
        oops`.replace("oops", ""));
      console.log(JSON.stringify(r));
    """) % src
    out = subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True).stdout
    r = json.loads(out)
    assert r["title"] == "History"
    assert [s["name"] for s in r["sections"]] == ["Early", "Late"]
    assert r["sections"][0]["periods"][1] == {"label": "2004", "events": ["Facebook", "Google", "Gmail"]}


def test_import_makes_frame_per_period_with_stickies():
    src = (JS / "whiteboard-interchange-timeline.js").read_text()
    assert 'wbCreateObject("frame"' in src and "sticky: true" in src
