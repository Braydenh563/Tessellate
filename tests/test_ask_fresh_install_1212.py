"""Source text: deep audit 1212 AI row 15 (L-chat-537). Ask on a fresh
install opened with "Ollama is not answering at http://127.0.0.1:11434"
though it answered from the notes: with no model chosen, it says what Ask
does without one and names no provider."""

from tests._app_js import app_js_text


def test_no_model_chosen_says_what_ask_does_without_one():
    js = app_js_text()
    body = js[js.index("function askAiOffCause("):]
    body = body[: body.index("\n  }\n")]
    fresh = body.index("s.chat_model_chosen === false")
    #: The unanswering-server sentence is Settings' own since L-ui-modernisation-492.
    assert fresh < body.index("s.ollama_running === false) return")
    assert "No model is set up, so Ask answers from your notes and the app’s help." in body
