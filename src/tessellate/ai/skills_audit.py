"""The built-in skill helpers and the notebook audit set.

Moved out of `skills.py` for its size cap (`_step`, `_READING_TOOLS` and `_AUDIT_SKILLS`);
`skills` imports all three, so `BUILTIN_SKILLS` and the module attributes are unchanged.
Like `skills`, free of app imports.
"""

from __future__ import annotations

# --- what ships with the app --------------------------------------------------
#
# These lived in `app.js` as BUILTIN_SKILLS, which meant the server could not
# resolve a skill the user clicked and every field added here had to be added
# there too. They are served from `GET /skills` now, the same way the web
# search providers are served rather than written out in the frontend.
#
# Every one of them names its tools. That is the point of the rebuild, and it
# is also roadmap §11a: a run offers those schemas instead of all 28, which is
# most of the fixed per-round overhead on a 3B model.
_READING_TOOLS = ["search_notes", "list_notes", "get_note", "count_notes"]

#: One built-in step, with its contract. A helper rather than a dict literal
#: per step because the contract is the point: every shipped step declares
#: what must be true when it finishes, and a helper makes a step that forgot
#: to look wrong on the page.
#:
#: **How the three are chosen, since this is a judgement and not a rule the
#: code can enforce:**
#:
#: - `tool_called` for a step that *looks*, a read, a search, an overview,
#:   an audit tool. There is always something to read, so a model that
#:   narrates instead of calling has certainly skipped the step. This is the
#:   reported failure ("I ran a skill and it ran no tools") and most of the
#:   shipped steps are this.
#: - `notes_changed` where the step exists to change something and the step
#:   before it found what to change. Used sparingly and deliberately: a run
#:   over a notebook with nothing to do would stall, which is honest but is
#:   not what somebody wants to read.
#: - `answer_only` for judgements, reports, and actions that may legitimately
#:   be a no-op ("merge the duplicate tags, if there are none, say so").
#:   Forcing a tool call there would stall a run for doing the right thing.
def _step(text: str, expects: str, *tools: str) -> dict:
    return {"text": text, "expects": expects, "tools": list(tools)}


# --- the notebook audit set ---------------------------------------------------
#
# Asked for directly: *"a skill that can do a full audit and clean up of my
# notebook: linking notes, removing inaccurate links, analysing categories and
# tags, retagging notes, adding and removing tags, changing categories, moving
# notes around, combining notes to declutter."*
#
# Deliberately **five skills rather than one**, and the reason is not tidiness:
#
# - A skill runs one step per turn, and a skill has at most ten steps. That
#   whole list is comfortably more than ten steps, so one "audit everything"
#   skill would either stop half-finished or have steps so broad that a 3B
#   model cannot tell whether it has done them.
# - Each of those jobs wants a *different* toolbox, and the allowlist is what
#   keeps a run cheap and safe. One skill needing every write tool in the app
#   is one skill that can do anything, offered the schemas to match.
# - They fail independently. A tag clean-up that goes wrong should not leave a
#   category reorganisation half-applied.
#
# The first is read-only on purpose. "Audit" and "clean up" are two requests,
# and running the one that changes 400 notes before you have read what it plans
# to do is not a thing anyone means to do twice.
#
# **Every step below names at most one tool**, which is Phase B of the skills
# reform rather than a style preference: in small-model mode a step is offered
# only the tools its contract names, and a step naming three is three schemas
# on the wire and three ways for a 4B model to pick the wrong one. Steps that
# used to say "read the notes **and** judge them" are two steps now, the "and"
# was the model's licence to do the first half and narrate the second.
_AUDIT_SKILLS: list[dict] = [
    {
        "name": "Notebook health check",
        "description": "A full audit: reports what needs fixing, changes nothing.",
        "when_to_use": "before a clean-up, or when the notebook feels disorganised",
        "prompt": (
            "Audit my whole notebook and report what needs attention. Do NOT "
            "change anything: this is a report, not a clean-up."
        ),
        "steps": [
            _step(
                "Get the notebook's overview: categories, tags and the total "
                "note count: in one notebook_overview call.",
                "tool_called",
                "notebook_overview",
            ),
            _step(
                "Name the categories that are nearly empty, and any that hold "
                "so much they are not really sorting anything.",
                "answer_only",
            ),
            _step(
                "Name the tags that look like duplicates of each other "
                "(singular and plural, different spellings, near-synonyms).",
                "answer_only",
            ),
            _step(
                "List a sample of the notes sitting in Uncategorised.",
                "tool_called",
                "list_notes",
            ),
            _step(
                "Say what those Uncategorised notes are actually about, so I "
                "can see which categories are missing.",
                "answer_only",
            ),
            _step(
                "Finish with a short numbered list of what to fix, worst "
                "first, naming which of the clean-up skills would fix each "
                "one. Remind me you changed nothing.",
                "answer_only",
            ),
        ],
        # No write tool at all. The safety property here is structural rather
        # than promised: the run cannot alter the notebook because it was never
        # offered anything that could.
        "tools": [*_READING_TOOLS, "notebook_overview"],
        #: The skill's own prompt says "do NOT change anything: this is a
        #: report". This is that sentence made checkable (Brief 13).
        "verify": {"tool": "count_notes", "expect": {"unchanged": True}},
    },
    {
        "name": "Clean up my tags",
        "description": "Merges duplicate tags and removes ones that don't fit.",
        "when_to_use": "when tags have drifted, plurals, synonyms, one-offs",
        "prompt": "Go through my tags, merge the duplicates, and remove the ones that don't fit.",
        "steps": [
            _step("List every tag I use, with its count.", "tool_called", "list_tags"),
            _step(
                "Group the tags that mean the same thing, singular and "
                "plural, different spellings, near-synonyms, and pick the "
                "best name for each group.",
                "answer_only",
            ),
            _step(
                "Merge each group with rename_tag, onto the name you picked; "
                "renaming a tag onto an existing one merges them. If you found "
                "no duplicates, say so and move on.",
                "tool_optional",
                "rename_tag",
            ),
            _step(
                "List the notes whose tags may not match what they actually "
                "say, so you have something to check.",
                "tool_called",
                "list_notes",
            ),
            _step(
                "Read each of those notes in full with get_note before judging "
                "its tags.",
                "tool_called",
                "get_note",
            ),
            _step(
                "Use tag_note to remove the tags that do not fit. If they all "
                "fit, say so rather than removing something to look busy.",
                "tool_optional",
                "tag_note",
            ),
            _step(
                "Use tag_note to add better tags where a note is under-tagged.",
                "tool_optional",
                "tag_note",
            ),
            _step(
                "Tell me every change you made, grouped by what kind it was.",
                "answer_only",
            ),
        ],
        "tools": ["list_notes", "get_note", "list_tags", "rename_tag", "tag_note"],
    },
    {
        "name": "Reorganise my categories",
        "description": "Proposes a category structure, then moves notes into it.",
        "when_to_use": "when Uncategorised is full or categories have stopped fitting",
        "prompt": "Reorganise my categories so they actually fit what I write about.",
        "steps": [
            _step("List my categories with their counts.", "tool_called", "list_categories"),
            _step(
                "Read a sample of notes from the biggest category and from "
                "Uncategorised.",
                "tool_called",
                "list_notes",
            ),
            _step(
                "Tell me the structure you propose, which categories to add, "
                "which to rename, which to merge, and why, before changing "
                "anything.",
                "answer_only",
            ),
            _step(
                "Create the categories you proposed with create_category. If "
                "you proposed none, say so.",
                "tool_optional",
                "create_category",
            ),
            _step(
                "Rename the categories whose names no longer fit, with "
                "rename_category.",
                "tool_optional",
                "rename_category",
            ),
            _step(
                "Merge the categories that are really the same thing, with "
                "merge_categories.",
                "tool_optional",
                "merge_categories",
            ),
            _step(
                "Read a note with get_note before deciding where it belongs, "
                "the choice has to be based on what it says.",
                "tool_called",
                "get_note",
            ),
            _step(
                "Move each note into the right category with edit_note: one "
                "call per note.",
                "tool_optional",
                "edit_note",
            ),
            _step("Tell me what you changed and how many notes moved.", "answer_only"),
        ],
        # `delete_category` is deliberately absent. It is destructive, so it
        # would stop the run for a confirm card on a step that is meant to be
        # bulk work: and merging is the operation that was actually wanted
        # anyway, since it keeps the notes together rather than scattering them
        # back into Uncategorised.
        "tools": [
            *_READING_TOOLS,
            "list_categories",
            "create_category",
            "rename_category",
            "merge_categories",
            "edit_note",
        ],
    },
    {
        "name": "Fix my links",
        "description": "Removes connections that don't hold up, and adds ones that should exist.",
        "when_to_use": "when the graph has links that no longer make sense",
        "prompt": "Check the links between my notes: remove the ones that don't hold up, add the ones that should be there.",
        "steps": [
            #: **A step may not ask for a judgement the model has no way to
            #: make** (the owner, with the run's own reasoning: "some of the
            #: skills need refining"). This read "Pick a well-connected note",
            #: and the model said so in as many words: *"I don't have a metric
            #: for 'well-connected' other than the output of related_notes"*.
            #: So it spent one attempt listing notes, picked one with no links
            #: at all, and only reached the call the step asked for on the
            #: third. The criterion was circular: the tool that measures how
            #: connected a note is, is the tool this step is asking it to
            #: call. Naming a note is now the step's only decision, and the
            #: recovery from a bad guess is written down rather than left to
            #: be worked out.
            #: **And it cannot pick a note it has not seen.** The owner, on
            #: reading the run's reasoning: "How can related notes be called
            #: if the model doesnt even know what notes there are to pick
            #: from". The model reached the same conclusion and called
            #: `list_notes` to find out, which was the sensible move and
            #: which this step then counted as a failure, because the
            #: contract named a different tool. The listing is a step of its
            #: own now, so the move the model already wanted to make is the
            #: one it is asked for.
            _step(
                "Call list_notes to see what is in the notebook.",
                "tool_called",
                "list_notes",
            ),
            _step(
                "Call related_notes on one of the notes that came back, to "
                "see what it links to and how. If it comes back with no "
                "links, call it again on a different one.",
                "tool_called",
                "related_notes",
            ),
            #: One call per note, said out loud, for the same reason: "read
            #: the notes on both ends of each link" is a loop the model has to
            #: hold in its head, and a small one narrates the loop instead of
            #: running it (measured: three attempts, no call, then a stall).
            _step(
                "Call get_note on each note at the other end of those links: "
                "one call per note, starting with the first.",
                "tool_called",
                "get_note",
            ),
            _step(
                "Say which of those links genuinely belong together and which "
                "do not, with a reason for each.",
                "answer_only",
            ),
            _step(
                "Use unlink_notes on the ones that do not hold up. If they all "
                "hold up, say so rather than removing one anyway.",
                "tool_optional",
                "unlink_notes",
            ),
            _step(
                "Use related_notes with include_suggestions to find notes that "
                "read alike but were never linked.",
                "tool_called",
                "related_notes",
            ),
            _step(
                "Read those pairs with get_note, a similar score is a hint, "
                "not a reason.",
                "tool_called",
                "get_note",
            ),
            _step(
                "Use link_notes only where the connection is real.",
                "tool_optional",
                "link_notes",
            ),
            _step(
                "Report what you unlinked and what you linked, with the reason "
                "for each.",
                "answer_only",
            ),
        ],
        "tools": [
            *_READING_TOOLS,
            "related_notes",
            "link_notes",
            "unlink_notes",
        ],
    },
    {
        "name": "Find notes worth combining",
        "description": "Spots fragments and duplicates that should be one note. Reports only.",
        "when_to_use": "when the same thing has been written down several times",
        "prompt": (
            "Find notes that are really the same thing written more than once, "
            "and show me what combining them would look like. Do not merge or "
            "delete anything yourself."
        ),
        "steps": [
            #: The listing first, for the reason "Fix my links" has it: a
            #: model cannot name a note it has not seen, and one asked to
            #: anyway either guesses an id or spends its attempts working out
            #: that it should list them, which the contract then counts as a
            #: failure for naming a different tool.
            _step(
                "Call list_notes to see what is in the notebook.",
                "tool_called",
                "list_notes",
            ),
            _step(
                "Call related_notes with include_suggestions on a few of "
                "those notes, to find ones that read alike but were never "
                "linked.",
                "tool_called",
                "related_notes",
            ),
            _step(
                "Read each candidate pair or group in full with get_note, a "
                "similar score is a hint and is often wrong.",
                "tool_called",
                "get_note",
            ),
            _step(
                "For each group that is genuinely the same thing, show me the "
                "combined note you would write, with the note ids it came from.",
                "answer_only",
            ),
            _step(
                "Link the members of each group together with link_notes, so "
                "they are easy to find again.",
                "tool_optional",
                "link_notes",
            ),
            _step(
                "Tell me you have not deleted or merged anything.",
                "answer_only",
            ),
        ],
        # Links, but no deletes: combining notes means deciding what to lose,
        # and that is not a judgement to hand a model over a whole notebook.
        # The proposed text comes back for the person to accept.
        "tools": [*_READING_TOOLS, "related_notes", "link_notes"],
    },
]


#: Names other modules and tests read through this one (a re-export is not an unused import).
__all__ = ['_AUDIT_SKILLS']
