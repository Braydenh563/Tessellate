"""L-chat-1108: a private chat picture's lightbox menu files it; the chat passes its id and state."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_lightbox_offers_add_to_the_image_library_for_a_private_picture() -> None:
    text = frontend_text("lightbox-read.js")
    assert "item.private ? lightboxPrivateMenu(item, lb)" in text
    assert "Add to the image library" in text
    assert "/library`, { method: on ? \"POST\" : \"DELETE\" }" in text


def test_the_chat_hands_the_lightbox_each_picture_id_and_state() -> None:
    text = frontend_text("chat-turn.js")
    assert text.count("private: i.private,") == 2
