"""Continue on the writing desk: the model's new writing is added after the draft (L-documents-1542).

Asked for the complete piece, Qwen2.5-1.5B reworded the settled draft in 2 of 3 runs ("getting ready" to
"well underway", "14 March" to "March 14th"). The model writes the next part only, and the draft is kept
in code; a reply that starts by repeating the draft has the repeat dropped.
"""

from __future__ import annotations


def appends(kind: str, draft: str | None) -> bool:
    """A Continue on a draft: the model's reply is added after the draft, never put in its place."""
    return (kind or "").strip().lower() == "continue" and bool((draft or "").strip())


def _join(draft: str) -> str:
    """What goes between the draft and the new writing: a space mid-sentence, else a new paragraph."""
    end = draft.rstrip()
    return " " if end and end[-1].isalnum() or end.endswith(",") else "\n\n"


def continued(draft: str, reply: str) -> str:
    """The draft unchanged, then the model's new writing."""
    kept = draft.rstrip()
    new = reply.strip()
    if new.startswith(kept):
        new = new[len(kept) :].strip()
    return kept + _join(kept) + new if new else draft


class ContinueStream:
    """The reply as it streams. On a Continue the box shows draft plus new writing as it comes, held while the
    reply is still a repeat of the draft; otherwise each piece passes through as written."""

    def __init__(self, draft: str | None, appending: bool) -> None:
        self.draft = draft or ""
        self.appending = appending
        self.reply = ""
        self.sent = ""

    def step(self, delta: str | None) -> str:
        """The text to add to what was already sent, or "" while there is nothing new to show."""
        if not delta:
            return ""
        self.reply += delta
        if not self.appending:
            return delta
        so_far = self.reply.strip()
        shown = self.draft if self.draft.strip().startswith(so_far) else continued(self.draft, so_far)
        if not (shown.startswith(self.sent) and len(shown) > len(self.sent)):
            return ""
        added, self.sent = shown[len(self.sent) :], shown
        return added

    def finished(self) -> str:
        """The whole reply, with the draft kept in front of it on a Continue; "" when the model wrote nothing."""
        text = self.reply.strip()
        return continued(self.draft, text) if self.appending and text else text
