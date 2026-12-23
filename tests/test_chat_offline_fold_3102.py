"""L-general-3102: at 390 the no-model banner stayed full height after the first answer (91 px, 55 folded)."""

from tests._css_paths import css_text


def test_the_phone_banner_folds_to_its_button_once_an_answer_is_up():
    css = css_text()
    rule = "#chat-main:has(.msg.assistant) #chat-offline"
    assert f"{rule} .ai-offline-text" in css and f"{rule} > :not(.icon-only, .ph)" in css
