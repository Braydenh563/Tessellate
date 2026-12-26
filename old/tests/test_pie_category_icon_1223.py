"""L-general-4100: a category pie's legend draws the category's icon, not only a swatch."""

from tests._app_js import frontend_text


def test_the_legend_wears_the_categorys_icon():
    chart = frontend_text("ask-chart.js")
    assert 'categoryMark(row.label, "ask-chart-mark")' in chart
    # a saved picture has no icon font and keeps the swatch
    assert 'querySelectorAll("foreignObject").forEach((node) => node.remove())' in frontend_text("chart-picture.js")
