"""L-general-3102: at 390 the no-model banner stayed full height after the first answer (91 px, 55 folded)."""

from tests._css_paths import css_text


def test_the_phone_banner_is_gone_once_an_answer_is_up():
    #: 09-editor.css hides it altogether, so the older fold to its button never applied.
    css = css_text()
    rule = "#tab-chat:has(#chat-messages > .msg.assistant) #chat-offline {"
    assert rule in css and css.split(rule, 1)[1].split("}", 1)[0].strip() == "display: none;"
