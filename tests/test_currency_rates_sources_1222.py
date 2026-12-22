"""Where a rate came from is said, not one date for the whole table (the owner,
2026-12-22): saving the form with a new date and the built-in numbers made
year-old rates look fresh in every answer. A date belongs only to the rates a
person changed; the rest are "the built-in rates from 1 June 2025"."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date

import pytest

from tessellate.ai import currency_rates, utilities
from tests._app_js import index_html_text

pytestmark = pytest.mark.usefixtures("app_state")

BUILT_IN = {code: rate for code, rate in currency_rates.RATES.items() if code != "USD"}
BUILT_SAID = "at the built-in rates from 1 June 2025."


@pytest.fixture(autouse=True)
def _built_in_after():
    yield
    currency_rates.configure_rates(None)


def _said(question: str) -> str:
    return utilities.answer(question)[0][1]


def _put(client, when: str, rates: dict) -> dict:
    got = client.put("/utilities/rates", json={"date": when, "rates": rates})
    assert got.status_code == 200, got.text
    return got.json()


def test_built_in_numbers_saved_with_a_new_date_stay_built_in(client):
    got = _put(client, "2026-12-22", BUILT_IN)
    assert got["built_in"] is True and got["own"] == {} and got["built_in_date"] == "2025-06-01"
    assert _said("100 usd in eur") == f"100 USD is about 88 EUR {BUILT_SAID}"
    assert client.get("/utilities/units").json()["rates_date"] == "2025-06-01"


def test_only_the_changed_rate_carries_the_new_date(client):
    got = _put(client, "2026-12-22", {**BUILT_IN, "EUR": 0.9})
    assert got["own"] == {"EUR": "2026-12-22"}
    assert _said("100 usd in eur") == "100 USD is about 90 EUR at your rate from 22 December 2026."
    assert _said("100 usd in gbp").endswith(BUILT_SAID)
    assert _said("90 eur in gbp") == (
        "90 EUR is about 74 GBP at your EUR rate from 22 December 2026 and the built-in GBP rate from 1 June 2025."
    )


def test_a_rate_kept_from_an_earlier_day_keeps_that_day(client):
    _put(client, "2026-10-01", {**BUILT_IN, "EUR": 0.9})
    got = _put(client, "2026-12-22", {**BUILT_IN, "EUR": 0.9, "GBP": 0.75})
    assert got["own"] == {"EUR": "2026-10-01", "GBP": "2026-12-22"}
    assert _said("90 eur in gbp").endswith("at your EUR rate from 1 October 2026 and your GBP rate from 22 December 2026.")
    _put(client, "2026-12-22", {**BUILT_IN, "EUR": 0.91, "GBP": 0.75})
    assert _said("91 eur in gbp").endswith("at your rates from 22 December 2026.")


def test_a_new_date_alone_redates_the_persons_rates_and_no_others(client):
    _put(client, "2026-10-01", {**BUILT_IN, "EUR": 0.9})
    got = _put(client, "2026-12-22", {**BUILT_IN, "EUR": 0.9})
    assert got["own"] == {"EUR": "2026-12-22"}
    assert _said("100 usd in gbp").endswith(BUILT_SAID)


def test_undo_puts_each_day_back(client):
    _put(client, "2026-10-01", {"EUR": 0.9})
    before = _put(client, "2026-11-01", {"EUR": 0.9, "GBP": 0.75})
    _put(client, "2026-12-22", {"EUR": 0.95})
    #: Undo sends the whole table back (it holds the bank's rates too), not the lines with their days.
    undone = client.put("/utilities/rates/table", json={"table": before["table"]}).json()
    assert undone["own"] == before["own"]


def test_a_rate_put_back_to_the_built_in_number_is_built_in_again(client):
    _put(client, "2026-10-01", {**BUILT_IN, "EUR": 0.9})
    assert _put(client, "2026-12-22", BUILT_IN)["built_in"] is True


def test_a_table_saved_before_this_keeps_working():
    #: The old shape: one date, every line of the form, one of them changed.
    currency_rates.configure_rates({"date": "2026-10-01", "rates": {**BUILT_IN, "EUR": 0.5}})
    assert _said("100 usd in eur") == "100 USD is about 50 EUR at your rate from 1 October 2026."
    assert _said("100 usd in gbp").endswith(BUILT_SAID)
    assert utilities.current_rates()[1] == date(2026, 10, 1)


def test_the_preference_keeps_each_day_and_drops_what_it_cannot_read(client):
    body = {"date": "2026-12-22", "rates": {"EUR": 0.9, "GBP": 0.75}, "dates": {"EUR": "2026-10-01", "GBP": "soon", "ZZZ": "2026-01-01"}}
    got = client.put("/preferences", json={"currency_rates": body}).json()["currency_rates"]
    assert got == {"date": "2026-12-22", "rates": {"EUR": 0.9, "GBP": 0.75}, "dates": {"EUR": "2026-10-01"}}
    assert _said("90 eur in gbp").endswith("your EUR rate from 1 October 2026 and your GBP rate from 22 December 2026.")


def test_the_form_says_where_the_numbers_come_from():
    html = index_html_text()
    form = " ".join(html[html.index('id="currency-rates-group"') : html.index('id="currency-rates-save"')].split())
    #: On the form itself, not only behind its "?".
    shown = form.split('id="currency-rates-from"', 1)[1]
    assert "typed in by hand" in shown and "Nothing is fetched" in shown
    assert "Date for the rates you change" in form


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_calculator_reads_the_figure_and_the_source_apart():
    from tests._app_js import JS_DIR

    source = (JS_DIR / "reply-kit.js").read_text(encoding="utf-8")
    start = source.index("const CALC_SOURCE")
    code = source[start : source.index("function replyCalcShow(")]
    said = [
        "100 USD is about 88 EUR at the built-in rates from 1 June 2025.",
        "90 EUR is about 74 GBP at your EUR rate from 1 October 2026 and the built-in GBP rate from 1 June 2025.",
        "100 USD is about 88 EUR at the rates from 1 June 2025.",
        "5 miles is 8.05 kilometres.",
    ]
    run = f"{code}\nconst said = {json.dumps(said)};\nconsole.log(JSON.stringify(said.map((a) => [calcFigure(a, true), calcSource(a)])));"
    out = json.loads(subprocess.run(["node", "-e", run], capture_output=True, text=True, check=True).stdout)
    assert out == [
        ["88 EUR", "At the built-in rates from 1 June 2025"],
        ["74 GBP", "At your EUR rate from 1 October 2026 and the built-in GBP rate from 1 June 2025"],
        ["88 EUR", "At the rates from 1 June 2025"],
        ["8.05 kilometres", ""],
    ]
