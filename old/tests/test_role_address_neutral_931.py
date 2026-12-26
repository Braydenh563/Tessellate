"""A role's ways to address you guess no gender (L-chat-931)."""
import re

from tessellate.ai import persona_roles, persona_roles_more

GENDERED = re.compile(r"\b(bro|brah|dude|sister|brother|man|sir|madam|lad|lass|guy|girl|boy|kinsman|liege)\b")


def test_no_address_guesses_a_gender():
    for table in (persona_roles.ROLES, persona_roles_more.ROLES):
        for name, role in table.items():
            for part in role.get("a", "").split("|"):
                assert not GENDERED.search(part), (name, part)
