"""Chat lines the no-model path cannot act on or read (L-chat-2221, L-chat-2226):
said plainly instead of searching the notes for them."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: Act-shaped lines with no handler (L-chat-2221): said plainly, never answered with unrelated notes.
_NO_HANDLER = lazy_compile(
    r"^(?:please )?(?:(?:make|create|start|build|open|set up) (?:me )?(?:a |an |the )?(?:new )?(?:board|whiteboard|mind ?map)s?\b"
    r"|(?:make|set|mark|turn) .{1,60} (?:private|public|hidden|locked)"
    r"|(?:share|publish|send) .{1,60} (?:note|notes|board|doc|document)"
    r"|forget\b.{0,60}"
    r"|(?:delete|erase|close|remove) (?:my )?(?:account|profile|everything|all (?:my )?(?:notes|data)))$",
    re.I,
)


#: A question that opens in Spanish, French, German or Italian (L-chat-2226): "quién es alice" searched the notes for "quién".
_FOREIGN = lazy_compile(
    r"^(?:[¿¡]|(?:quién|quien|qué|cómo|dónde|cuándo|cuál|cuánto|cuántos|cuántas|por qué|où|pourquoi|qui est|qu'est-ce|wer ist|wo ist|warum|wann ist|chi è|dov'è|perché)\b)",
    re.I,
)


def kind(text: str) -> str | None:
    if _NO_HANDLER.match(text):
        return "no_handler"
    return "foreign" if _FOREIGN.match(text) else None


ANSWERERS = {
    "no_handler": lambda ask: [("phrase", "utility_no_handler")],
    "foreign": lambda ask: [("phrase", "utility_foreign")],
}
