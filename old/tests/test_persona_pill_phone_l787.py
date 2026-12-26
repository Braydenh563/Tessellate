"""Source text: focus landing and a button title need a layout, so they are read from the scripts.

At phone width the persona pill's menu opens as a sheet and its focus must land on the chosen row,
not on the sheet's Close (L-chat-787); the gear says who is answering.
"""
from tests._app_js import app_js_text


def test_a_sheet_menu_focuses_its_chosen_row_before_the_close_button():
    text = app_js_text()
    chosen = text.index("""card.querySelector('.menu-item[aria-checked="true"]')""")
    assert chosen < text.index('card.querySelector("button, [href]")', chosen - 200)


def test_the_gear_names_the_persona():
    assert "Chat options: answering as ${persona.value}" in app_js_text()
