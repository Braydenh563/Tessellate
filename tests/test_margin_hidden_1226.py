"""A margin note hidden with Not this can be seen and brought back after the toast has gone (L-ui-modernisation-9500)."""

from tests._live_server import run_node


def test_a_hidden_margin_note_is_listed_in_settings_and_comes_back(tmp_path):
    out = run_node(tmp_path, "_margin_hidden_live.js")
    assert out["gone"] == 0, out
    assert out["row"]["said"] == "Starter careBeside Bread week", out
    assert out["row"]["inside"] and out["row"]["height"] >= 24, out
    assert out["back"] == 1, out
