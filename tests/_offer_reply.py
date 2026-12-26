"""What the server takes a reply to an offer as, in the order `chat_request.take_up_offer` asks: for tests of the reading."""

from tessellate.ai import composer_offers


def taken(question, history, now=None):
    """The sentence the reply stands for, or None when it takes up nothing."""
    if said := composer_offers.listed(question, history, now):
        return said
    found = composer_offers.read(question, history, now)
    return (found.said or None) if found else None
