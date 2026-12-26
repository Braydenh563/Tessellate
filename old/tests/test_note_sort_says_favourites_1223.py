"""L-ui-modernisation-3251: with favourites in the list, the sort's name says they come first."""

from tests._app_js import frontend_text


def test_the_date_orders_name_the_favourites_that_lead():
    assert "Favourites, then ${option.value}" in frontend_text("notes-list-view.js")
