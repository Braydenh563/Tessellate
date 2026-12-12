"""Source text: the page applies a tool result's `client` part in the browser, which no server test can run (L-chat-403 and 404)."""

from tests._app_js import app_js_text


def test_the_stream_hands_a_tool_clients_part_to_the_page():
    js = app_js_text()
    assert "if (event.ok && event.client) chatOpenActTarget.client(event.client);" in js


def test_the_page_applies_a_setting_and_a_download():
    js = app_js_text()
    body = js[js.index("function applyToolClient"):][:400]
    assert "chatOpenActTarget.setting(client.setting.key, client.setting.value)" in body
    assert 'kind: "export"' in body and "client.download" in body
