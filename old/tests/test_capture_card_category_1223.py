"""L-ui-modernisation-3250: the capture card says where a note is filed."""

from tests._app_js import frontend_text


def test_the_card_offers_a_category_and_saves_it():
    more = frontend_text("capture-card-more.js")
    assert '"data-cc": "category"' in more and "fillCategoryOptions(filing)" in more
    card = frontend_text("capture-card.js")
    assert "category: captureCard.category" in card
    assert "if (draft.category) body.category = draft.category" in card
