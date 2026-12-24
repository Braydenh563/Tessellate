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
    assert "/js/whiteboard-interchange-drawio.js" in (JS / "lazy-entries.js").read_text()


def _timeline_src():
    #: The timeline reader is folded into the draw.io file (one request per file); its closure is the text after the marker.
    whole = (JS / "whiteboard-interchange-drawio.js").read_text()
    return whole.split("//: Folded in from whiteboard-interchange-timeline.js", 1)[1].split("\n", 1)[1].rsplit("})();", 1)[0]


def test_parser_reads_sections_periods_events():
    src = _timeline_src()
    prog = textwrap.dedent("""
      const window = globalThis;  // the browser's window is its global object; the file writes through `globalThis`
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
    src = _timeline_src()
    assert 'wbCreateObject("frame"' in src and "sticky: true" in src
