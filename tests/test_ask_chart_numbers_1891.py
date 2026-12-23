"""Source text: the sticky head, scroll box and Total row are CSS and DOM, asserted by measurement in the browser (below).

L-chat-1891: a chart's 'The numbers' fold is a counted, capped, readable table (measured 2026-12-21, 40 daily
rows: scroll area 224px of 1140px, header sticky at gap 0, first row 'Nov 1, 2026', foot 'Total 40')."""

from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]


def test_the_numbers_fold_is_counted_readable_capped_and_totalled():
    js = frontend_text("ask-chart.js")
    table = js[js.index("function askChartTable"):js.index("async function askChartSave")]
    assert 'setLabel(summary, `ph:table The numbers (${chart.rows.length})`)' in table
    assert "askChartWhen(row.label)" in table
    assert 'createTFoot' in table and '"Total"' in table
    assert 'scroll.className = "ask-chart-scroll"' in table
    assert "const found = /^(\\d{4})-(\\d{2})(?:-(\\d{2}))?$/" in table


def test_the_scroll_is_capped_and_the_head_stays():
    css = (ROOT / "frontend" / "css" / "03-dashboard-widgets.css").read_text(encoding="utf-8")
    block = css[css.index(".ask-chart-scroll {"):]
    assert "max-height: calc(var(--space-6) * 14);" in block[:120] and "overflow: auto;" in block[:160]
    assert "position: sticky;" in css[css.index(".ask-chart-table thead th"):][:140]
