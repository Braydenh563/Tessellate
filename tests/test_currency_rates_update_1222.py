"""Source text: the button, the palette row and the one place the page asks the bank are read from the markup and
the script; the press itself was driven in a browser at 1440, 1024 and 390. The rest is behaviour.

Update rates (the owner, 2026-12-22; supersedes CHAT_PLAN decision 43's "never fetched"): the European
Central Bank's daily file is asked for only when a person presses, read with a size limit, a time limit and a
reader that refuses entities, and laid under the rates a person typed. A file that is not the one expected
changes nothing. The transport is a fake throughout; no test here reaches the bank."""

from __future__ import annotations

import io
from datetime import date, datetime, timezone

import pytest

from tessellate.ai import acts, commands, currency_rates, currency_update, utilities
from tessellate.core import deps, egress, extra_downloads
from tests._clock import pin_clock

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
BANK_SAID = "at the European Central Bank's rates from 21 December 2026."
BUILT_SAID = "at the built-in rates from 1 June 2025."

#: Per euro, as the bank writes them; CZK and TRY are currencies this app does not name.
PER_EURO = {
    "USD": "1.2500", "JPY": "180.00", "CZK": "24.1", "DKK": "7.4600", "GBP": "0.87500", "SEK": "11.000", "CHF": "0.9300",
    "NOK": "11.800", "TRY": "50.1", "AUD": "1.7700", "BRL": "6.2000", "CAD": "1.6200", "CNY": "8.1000", "HKD": "9.7000",
    "INR": "106.00", "KRW": "1700.00", "MXN": "22.000", "NZD": "2.0000", "SGD": "1.5500", "ZAR": "20.000", "PLN": "4.2500",
}


def bank_file(rates: dict | None = None, day: str = "2026-12-21", head: str = "", dated: int = 1) -> bytes:
    rows = "".join(f"<Cube currency='{code}' rate='{rate}'/>" for code, rate in (PER_EURO if rates is None else rates).items())
    days = f'<Cube time="{day}">{rows}</Cube>' * dated
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>{head}'
        '<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">'
        "<gesmes:subject>Reference rates</gesmes:subject><gesmes:Sender><gesmes:name>European Central Bank</gesmes:name></gesmes:Sender>"
        f"<Cube>{days}</Cube></gesmes:Envelope>"
    ).encode()


class Bank:
    """The bank's site as the network would answer it."""

    def __init__(self) -> None:
        self.raw = bank_file()
        self.error: Exception | None = None
        self.asked: list[tuple[str, float]] = []

    def open(self, url: str, seconds: float):  # noqa: ANN201
        self.asked.append((url, seconds))
        if self.error:
            raise self.error
        return io.BytesIO(self.raw)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


@pytest.fixture(autouse=True)
def bank(app_state, monkeypatch):
    site = Bank()
    monkeypatch.setattr(extra_downloads, "_open_url", site.open)
    yield site
    currency_rates.configure_rates(None)
    egress.set_offline_lock(False)


def _said(question: str) -> str:
    return utilities.answer(question)[0][1]


def _press(client) -> dict:
    got = client.post("/utilities/rates/update")
    assert got.status_code == 200, got.text
    return got.json()


# --- a press ------------------------------------------------------------------


def test_a_press_takes_the_banks_rates_with_their_own_date(client, bank):
    got = _press(client)
    assert [url for url, _seconds in bank.asked] == ["https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"]
    assert bank.asked[0][1] <= 15
    #: 1.25 dollars and 0.875 pounds a euro: 0.8 euros and 0.7 pounds a dollar.
    assert got["rates"]["EUR"] == 0.8 and got["rates"]["GBP"] == 0.7 and got["rates"]["JPY"] == 144.0
    assert set(got["rates"]) == set(currency_rates.RATES), "a currency the app does not name is left out"
    assert got["bank"]["date"] == "2026-12-21" and "GBP" in got["bank"]["codes"] and got["own"] == {}
    assert got["changed"] is True and "21 December 2026" in got["message"]
    assert _said("100 usd in eur") == f"100 USD is about 80 EUR {BANK_SAID}"
    assert client.get("/utilities/units").json()["rates_date"] == "2026-12-21"


def test_the_rates_are_kept_for_the_next_start(client):
    _press(client)
    kept = deps.get_config().get_preference(currency_rates.RATES_PREFERENCE, {})
    currency_rates.configure_rates(None)
    assert _said("100 usd in eur").endswith(BUILT_SAID)
    currency_rates.configure_rates(kept)
    assert _said("100 usd in eur").endswith(BANK_SAID)


def test_nothing_is_asked_without_a_press(client, bank):
    for path in ("/utilities/rates", "/utilities/units", "/preferences"):
        assert client.get(path).status_code == 200
    _said("100 usd in eur")
    client.put("/utilities/rates", json={"date": "2026-12-01", "rates": {"EUR": 0.9}})
    assert bank.asked == []


def test_a_second_press_on_the_same_day_changes_nothing_and_says_so(client):
    _press(client)
    again = _press(client)
    assert again["changed"] is False and "newest" in again["message"] and "21 December 2026" in again["message"]


def test_a_currency_the_bank_leaves_out_keeps_the_built_in_rate_and_date(client, bank):
    bank.raw = bank_file({code: rate for code, rate in PER_EURO.items() if code != "BRL"})
    got = _press(client)
    assert got["rates"]["BRL"] == currency_rates.RATES["BRL"] and "BRL" not in got["bank"]["codes"]
    assert "BRL" in got["message"]
    assert _said("10 usd in brl").endswith(BUILT_SAID)
    assert _said("10 eur in brl").endswith(
        "at the European Central Bank's EUR rate from 21 December 2026 and the built-in BRL rate from 1 June 2025."
    )


# --- the person's own rates ----------------------------------------------------


def test_a_typed_rate_is_kept_and_named(client):
    client.put("/utilities/rates", json={"date": "2026-10-01", "rates": {"EUR": 0.9}})
    got = _press(client)
    assert got["rates"]["EUR"] == 0.9 and got["own"] == {"EUR": "2026-10-01"} and got["rates"]["GBP"] == 0.7
    assert "yours" in got["message"].lower() and "EUR" in got["message"]
    assert _said("90 eur in gbp").endswith(
        "at your EUR rate from 1 October 2026 and the European Central Bank's GBP rate from 21 December 2026."
    )


def test_a_typed_rate_that_equals_the_banks_is_still_the_persons(client, bank):
    client.put("/utilities/rates", json={"date": "2026-10-01", "rates": {"EUR": 0.8}})
    assert _press(client)["own"] == {"EUR": "2026-10-01"}
    bank.raw = bank_file({**PER_EURO, "USD": "1.0000"}, day="2026-12-22")
    assert _press(client)["rates"]["EUR"] == 0.8


def test_the_form_saved_after_an_update_claims_only_the_line_changed(client):
    shown = _press(client)["rates"]
    got = client.put("/utilities/rates", json={"date": "2026-12-22", "rates": {**shown, "GBP": 0.75}}).json()
    assert got["own"] == {"GBP": "2026-12-22"} and got["rates"]["EUR"] == 0.8
    assert _said("100 usd in eur").endswith(BANK_SAID)


def test_typing_the_built_in_number_over_the_banks_is_the_persons_choice(client):
    shown = _press(client)["rates"]
    got = client.put("/utilities/rates", json={"date": "2026-12-22", "rates": {**shown, "EUR": currency_rates.RATES["EUR"]}}).json()
    assert got["own"] == {"EUR": "2026-12-22"}


def test_leaving_a_typed_line_out_takes_the_banks_for_it(client):
    client.put("/utilities/rates", json={"date": "2026-10-01", "rates": {"EUR": 0.9}})
    _press(client)
    got = client.put("/utilities/rates", json={"date": "2026-12-22", "rates": {}}).json()
    assert got["own"] == {} and got["rates"]["EUR"] == 0.8 and got["bank"]["date"] == "2026-12-21"


def test_undo_puts_the_table_back_as_it_was(client):
    client.put("/utilities/rates", json={"date": "2026-10-01", "rates": {"EUR": 0.9}})
    before = client.get("/utilities/rates").json()
    after = _press(client)
    back = client.put("/utilities/rates/table", json={"table": before["table"]}).json()
    assert back["rates"] == before["rates"] and back["own"] == before["own"] and back["bank"] is None
    again = client.put("/utilities/rates/table", json={"table": after["table"]}).json()
    assert again["rates"] == after["rates"] and again["bank"] == after["bank"]


def test_back_to_the_built_in_rates_drops_the_banks_too(client):
    _press(client)
    got = client.delete("/utilities/rates").json()
    assert got["built_in"] is True and got["bank"] is None and got["rates"] == currency_rates.RATES


# --- a file that is not the one expected -----------------------------------------


BOMB = '<!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'
BROKEN = {
    "empty": b"",
    "not xml": b"<html><body>Service unavailable",
    "a page": b"<html><body>Service unavailable</body></html>",
    "not text": b"\xff\xfe\x00\x01" * 20,
    "entities": bank_file(head=BOMB),
    "a doctype": bank_file(head='<!DOCTYPE x SYSTEM "http://example.com/x.dtd">'),
    "too long": bank_file() + b" " * currency_update.LIMIT,
    "no dollar": bank_file({code: rate for code, rate in PER_EURO.items() if code != "USD"}),
    "a dollar of nothing": bank_file({**PER_EURO, "USD": "0"}),
    "a dollar that is no number": bank_file({**PER_EURO, "USD": "NaN"}),
    "mostly missing": bank_file({"USD": "1.25", "GBP": "0.875"}),
    "all absurd": bank_file({code: "1" if code == "USD" else "999999" for code in PER_EURO}),
    "no day": bank_file(day=""),
    "a day that is none": bank_file(day="2026-13-40"),
    "a day to come": bank_file(day="2027-06-01"),
    "a day older than the built-in rates": bank_file(day="2020-01-02"),
    "two days": bank_file(dated=2),
    "nested deep": b"<a>" * 4000 + b"</a>" * 4000,
}


@pytest.mark.parametrize("name", BROKEN)
def test_a_changed_or_broken_file_leaves_the_rates_as_they_were(client, bank, name):
    client.put("/utilities/rates", json={"date": "2026-10-01", "rates": {"EUR": 0.9}})
    before = client.get("/utilities/rates").json()
    bank.raw = BROKEN[name]
    got = client.post("/utilities/rates/update")
    assert got.status_code == 502, got.text
    assert got.json()["detail"] == currency_update.SENTENCES["changed"] and "\n" not in got.json()["detail"]
    assert client.get("/utilities/rates").json() == before


@pytest.mark.parametrize("bad", ["-0.8", "0", "inf", "nan", "1e2", "1_0", "0x1", "", "0.87,5", "999999", "0.000001", "\u0661"])
def test_one_absurd_number_is_not_taken_and_the_rest_are(client, bank, bad):
    bank.raw = bank_file({**PER_EURO, "GBP": bad})
    got = _press(client)
    assert got["rates"]["GBP"] == currency_rates.RATES["GBP"] and "GBP" not in got["bank"]["codes"]
    assert got["rates"]["EUR"] == 0.8


@pytest.mark.parametrize("error", [OSError("no route"), TimeoutError("slow"), ConnectionResetError()])
def test_no_connection_leaves_the_rates_and_says_so(client, bank, error):
    bank.error = error
    got = client.post("/utilities/rates/update")
    assert got.status_code == 502 and got.json()["detail"] == currency_update.SENTENCES["unreachable"]
    assert client.get("/utilities/rates").json()["built_in"] is True


def test_the_offline_lock_refuses_in_its_usual_words(client, bank):
    egress.set_offline_lock(True)
    got = client.post("/utilities/rates/update")
    assert got.status_code == 409
    assert got.json()["detail"] == "Offline lock is on: updating the exchange rates needs the internet. Turn it off in Settings, Privacy."
    assert bank.asked == []


def test_a_file_that_trickles_in_is_given_up_on(monkeypatch):
    clock = iter(range(0, 10_000, 5))
    monkeypatch.setattr(extra_downloads.time, "monotonic", lambda: next(clock))

    class Trickle(io.BytesIO):
        def read1(self, _size=-1):  # noqa: ANN001, ANN202
            return b"x"

    monkeypatch.setattr(extra_downloads, "_open_url", lambda url, seconds: Trickle())
    with pytest.raises(TimeoutError):
        extra_downloads.read_small("https://example.com/x", 4096, "a test", seconds=10)


def test_a_redirect_off_https_is_not_followed():
    import urllib.error
    import urllib.request

    handler = extra_downloads._StayOnHttps()
    asked = urllib.request.Request("https://www.ecb.europa.eu/x.xml")
    with pytest.raises(urllib.error.HTTPError):
        handler.redirect_request(asked, io.BytesIO(), 302, "Found", {}, "http://www.ecb.europa.eu/x.xml")
    assert handler.redirect_request(asked, io.BytesIO(), 302, "Found", {}, "https://www.ecb.europa.eu/y.xml") is not None


def test_a_stored_table_that_is_nonsense_is_the_built_in_one():
    for saved in ({"bank": 3}, {"bank": {"date": "soon", "rates": {"EUR": 0.8}}}, {"bank": {"date": "2026-12-21", "rates": {"EUR": -1, "ZZZ": 2}}}):
        currency_rates.configure_rates(saved)
        assert currency_rates.current_rates() == (currency_rates.RATES, date(2025, 6, 1))


# --- in chat ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "said",
    ["update the exchange rates", "Update exchange rates", "please update my currency rates", "get today's exchange rates", "refresh the currency rates",
     "fetch the latest exchange rates from the European Central Bank", "can you update the exchange rates?", "update rates"],
)
def test_chat_reads_the_ask(said):
    parsed = acts.parse(said, NOW.replace(tzinfo=None))
    assert parsed and parsed["intent"] == "update_rates", parsed


@pytest.mark.parametrize("said", ["update the exchange rate note", "how do I update the exchange rates?", "what are exchange rates", "update the heart rates", "get the mortgage rates"])
def test_other_sentences_are_not_taken(said):
    parsed = acts.parse(said, NOW.replace(tzinfo=None))
    assert not parsed or parsed["intent"] != "update_rates", parsed


def test_chat_waits_for_confirm_then_updates_and_undo_puts_it_back(session, bank):
    planned = acts.preview(session, acts.parse("update the exchange rates", NOW.replace(tzinfo=None)))
    assert planned["card"] and bank.asked == [], "nothing is fetched before Confirm"
    done = commands.run(session, planned["card"]["steps"])
    assert len(bank.asked) == 1 and _said("100 usd in eur").endswith(BANK_SAID)
    commands.run(session, done["undo"])
    assert _said("100 usd in eur").endswith(BUILT_SAID)


def test_chat_under_the_offline_lock_offers_no_card(session, bank):
    egress.set_offline_lock(True)
    planned = acts.preview(session, acts.parse("update the exchange rates", NOW.replace(tzinfo=None)))
    assert not planned.get("card") and "Offline lock is on" in planned["line"] and bank.asked == []


def test_chat_says_when_the_file_could_not_be_read(session, bank):
    planned = acts.preview(session, acts.parse("update the exchange rates", NOW.replace(tzinfo=None)))
    bank.raw = b"nothing"
    said = commands.run(session, planned["card"]["steps"])
    assert said["summary"] == currency_update.SENTENCES["changed"] and not said["ok"]
    assert _said("100 usd in eur").endswith(BUILT_SAID)


# --- the page ----------------------------------------------------------------------


def test_the_press_is_in_settings_and_the_palette():
    from tests._app_js import app_js_text, index_html_text

    html, js = index_html_text(), app_js_text()
    for needed in ('id="currency-rates-update"', 'id="currency-rates-bank"', "Update rates</button>", "Back to built-in rates</button>"):
        assert needed in html, needed
    assert "Update exchange rates" in js and "showSettingsSection.updateCurrencyRates()" in js
    #: The one place the page asks for it, so nothing else can fetch.
    assert js.count('writeCurrencyRates("/update", "POST")') == 1 and js.count("/utilities/rates/update") == 0


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="needs node")
def test_the_calculator_reads_the_banks_source():
    import json
    import subprocess

    from tests._app_js import JS_DIR

    source = (JS_DIR / "reply-kit.js").read_text(encoding="utf-8")
    code = source[source.index("const CALC_SOURCE") : source.index("function replyCalcShow(")]
    said = f"100 USD is about 80 EUR {BANK_SAID}"
    out = subprocess.run(["node", "-e", f"{code}\nconsole.log(JSON.stringify([calcFigure({json.dumps(said)}, true), calcSource({json.dumps(said)})]))"], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == ["80 EUR", "At the European Central Bank's rates from 21 December 2026"]
