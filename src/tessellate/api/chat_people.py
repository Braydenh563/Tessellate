"""Who a chat question names, by any of their names (w-nicknames-1222): "when is Gen's birthday" is answered from the
note that says Genevieve. The composer reads the names as synonyms for that one question; a model is told in a line."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.ai import nickname_words, realise
from tessellate.entry import people_names
from tessellate.repo import other_names


def _said_in(notes: list[dict], name: str) -> bool:
    """Whether an ordinary word that is a name ("Buddy") is only ever the person in these notes."""
    holding = [text for n in notes if name.casefold() in (text := str(n.get("content") or "")).casefold()]
    return bool(holding) and all(people_names.says(text, name) for text in holding)


def groups(session: Session, notes: list[dict]) -> list[list[str]]:
    """Everyone with other names: each person's names, less an ordinary word these notes also use as a word."""
    return [
        [name for name in person.said if not people_names.is_ordinary(name) or people_names.kind_of(name) == "short" or _said_in(notes, name)]
        for person in people_names.book(session).people
    ]


def with_told(session: Session, question: str, payload: dict) -> dict:
    """The model's payload, its profile saying which names in the question are one person."""
    return {**payload, "profile": f"{payload['profile']} {told(session, question)}".strip()}


def told(session: Session, question: str) -> str:
    """What a model reads after the profile: "Genevieve is also called Gen". Empty when the question names nobody who has other names."""
    return " ".join(f"{p.name} is also called {', '.join(p.others)}; they are one person." for p in people_names.book(session).named_in(question)[:5])


def nickname_events(session: Session, question: str) -> list[dict] | None:
    """"What is Genevieve's nickname", with a model up or not: the names set for them, else the one their notes give.
    None leaves the question to the notes."""
    who = nickname_words.asks(question)
    held = [e for e in people_names.holders(session, who) if e.kind in (None, "person")] if who else []
    if len(held) != 1:
        return None
    name, others = held[0].name, people_names.names_of(held[0])[1:]
    if others:
        return [{"type": "answer", "delta": f"{name} is also called {realise.join_items(others)}."}]
    offers = other_names.offered(session, held[0], [])
    if not offers:
        return None
    given = offers[0]["name"]
    return [{"type": "answer", "delta": f"Your notes call {name} {given}: “{offers[0]['said']}”. Say “{given} is {name}'s nickname” to keep it."}]
