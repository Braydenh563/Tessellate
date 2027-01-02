"""Preferences, audit-log viewer, data export, and recycle-bin
maintenance.
"""

from __future__ import annotations

import logging
import os
import re
import sys
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response

from pydantic import BaseModel, Field, field_validator

from sqlalchemy.orm import Session

from tessellate import __version__
from tessellate.core import limits
from tessellate.ai import budget as run_budget
from tessellate.ai import librarian, persona_draft, presets, recognise, skill_composer, skills, writing_guides
from tessellate.ai.writing_guides import MAX_GUIDES, GuideItem
from tessellate.entry.settings_apply import (  # the write path lives there
    _apply_preference,
    _heard,
    _validated_preference,
    _wake_autonomous,
    register_validator,
)
from tessellate.core import backup_bundle, deps, desktop_entry, hotkey, launch_proof, opening, ring_times
from tessellate.core.config import default_preferences
from tessellate.core.database import utcnow
from tessellate.core.deps import get_session
from tessellate.entry import manager
from tessellate.search import websearch
from tessellate.api.this_computer import REFUSAL, holds_proof, is_another_device, runs_on_this_computer, set_here_cookie, this_computer_only

router = APIRouter(tags=["settings"])

#: Routes in this module that must work **before** the notebook is unlocked.
#: Included in `app.py` without the `locked` dependency, deliberately and
#: only for the client-error sink below, see its docstring.
open_router = APIRouter(tags=["settings"])

# Preferences the user may change from the UI, a deliberate allowlist
# so a stray request can't scribble on model settings (those have their
# own validated endpoints in routes_models).
class AvatarStyle(BaseModel):
    """How the person's own generated face is drawn, beyond their name.

    `variant` is which take on the name (0 is the name's own; each shuffle
    moves it on), and the rest override one part each: an empty string
    leaves the part to the name, "none" takes it away, and anything else is
    the part's own key in avatars.js. Short lower-case words only, so a value
    can never be more than a key the drawing code looks up.
    """

    variant: int = Field(default=0, ge=0, le=9999)
    mood: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    hair: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    outfit: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    hat: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    eyewear: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    hand: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    # The skin tone and the hair colour, by name ("fair", "chestnut").
    # Either may be a colour of the person's own instead, `#rrggbb` and nothing looser.
    skin: str = Field(default="", max_length=20, pattern=r"^([a-z]*|#[0-9a-f]{6})$")
    hairtone: str = Field(default="", max_length=20, pattern=r"^([a-z]*|#[0-9a-f]{6})$")
    # "feminine" or "masculine" chooses the look your face is drawn with;
    # empty leaves it to the name and to Appearance, Face looks.
    look: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    # The wider wardrobe (L-general-8500): what it is, a whole costume, and a
    # part or a colour each; "set" is "fresh" once Shuffle dresses the rest.
    kind: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    coat: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    costume: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    build: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    eyes: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    eyetone: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    beard: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    marks: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    ears: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    neck: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    back: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    sleeves: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    bottoms: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    shoes: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    outfittone: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    bottomtone: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    hattone: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    extratone: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    handtone: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")
    set: str = Field(default="", max_length=20, pattern=r"^[a-z]*$")

    @field_validator("*", mode="after")
    @classmethod
    def _not_retired(cls, value: str | int, info) -> str | int:
        """A part taken out of the drawing is left to the name, not kept."""
        return "" if value in RETIRED_AVATAR_PARTS.get(info.field_name, ()) else value


#: **Parts taken out of the drawing** (INBOX 426 w, 90.png). A style saved
#: before a part was removed keeps naming it: the rude gesture came out of
#: the held things (INBOX 426 j) and a saved `hand: "middlefinger"` left
#: Your look's Holding select empty, a value none of its options has. The
#: frontend owns the lists of parts (avatars.js); the server knows only
#: what has been retired, and drops it both ways: on save (the validator
#: above) and on read (`_clean_avatar_style`), for a style saved before.
RETIRED_AVATAR_PARTS: dict[str, frozenset[str]] = {"hand": frozenset({"middlefinger"})}


#: The parts of the wider wardrobe. A style names some twenty of them, nearly always one or two, so an empty one is not sent.
_NEW_AVATAR_PARTS = frozenset(list(AvatarStyle.model_fields)[list(AvatarStyle.model_fields).index("kind") :])


def _clean_avatar_style(raw: object) -> dict:
    """A saved style as it may be drawn now: only the parts, each a valid
    word and not retired. A key that is no part, or a value that fails the
    part's own rule, is dropped, not the whole style."""
    if not isinstance(raw, dict):
        return {}
    clean: dict = {}
    for name in AvatarStyle.model_fields:
        if name not in raw:
            continue
        try:
            value = getattr(AvatarStyle(**{name: raw[name]}), name)
        except ValueError:
            continue
        if value == "" and (raw[name] != "" or name in _NEW_AVATAR_PARTS):
            continue
        clean[name] = value
    return clean


class TemplateItem(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    content: str = Field(max_length=2000)
    # Optional one-liner shown in the Settings list and as the entry-template
    # option's tooltip: same shape as SkillItem.description below.
    description: str = Field(default="", max_length=200)


class StyleSetItem(BaseModel):
    """A saved set of document styles (documents-styles.js): the front matter's own keys and words, under a name."""

    name: str = Field(min_length=1, max_length=40)
    values: dict[str, str]

    @field_validator("values")
    @classmethod
    def _small_values(cls, value: dict) -> dict:
        if len(value) > 11 or any(not re.fullmatch(r"(style|heading)-[a-z0-9-]{1,20}", k) or len(v) > 120 for k, v in value.items()):
            raise ValueError("That is not a set of document styles")
        return value


# The names BUILTIN_TEMPLATES in app.js ships (tests/test_notes_extras_api.py
# pins the two sets to each other). The templates themselves (their markdown
# bodies) only ever lived in the frontend; Wave B never gave the server a
# reason to know their content. A `custom_templates` item carrying one of
# these names is that built-in's *edit* (INBOX 409, "templates cant be
# edited"): the persona shape, where an override lives under the shipped
# name in the same list as the person's own and removing it is the reset.
# `_validated_templates` used to refuse these names outright, which is what
# made the built-ins uneditable; now the only collision it refuses is two
# items with one name.


#: The em dash, kept as a lookup rather than written literally so this file
#: (and `tests/test_no_em_dashes.py`, which reads every file under `src/`)
#: passes its own rule the same way `tests/test_no_em_dashes.py` reads its
#: own copy of the character.
_EM_DASH = chr(0x2014)


class PersonaItem(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    prompt: str = Field(min_length=1, max_length=2000)
    #: The words that rotate beside the thinking dots while this persona is
    #: answering (the owner: rotating "thinking words" like Claude Code's,
    #: "customisable per persona"). Empty (the default for every persona that
    #: has never set one) means "use the app's default list, or the built-in
    #: persona's own list"; frontend/js/sheets-selects.js resolves which. Stored
    #: here rather than in localStorage for the same reason the writing
    #: dictionary is: a list built by hand should survive a cleared browser
    #: and travel with the daily backup.
    thinking_words: list[str] = Field(default_factory=list)

    @field_validator("thinking_words")
    @classmethod
    def _bounded_thinking_words(cls, words: list[str]) -> list[str]:
        cleaned = [w.strip() for w in words if w.strip()]
        if not cleaned:
            return []  # "use the default list", not "a list of nothing"
        if not (limits.WORDS_MIN <= len(cleaned) <= limits.WORDS_MAX):
            raise ValueError(
                f"thinking words: {limits.WORDS_MIN} to {limits.WORDS_MAX} items, got {len(cleaned)} (or leave it empty "
                "to use the default list)"
            )
        for word in cleaned:
            if len(word) > limits.WORD_CHARS:
                raise ValueError(f'thinking word "{word}" is longer than {limits.WORD_CHARS} characters')
            if "!" in word:
                raise ValueError(f'thinking word "{word}" must not use an exclamation mark')
            if _EM_DASH in word:
                raise ValueError(f'thinking word "{word}" must not use an em dash')
            #: A loose sentence-case check: reject a word typed in
            #: ALL CAPS (the app's own copy rule, CLAUDE.md section 2 item
            #: 6), which is the one case this can tell apart from a
            #: deliberate acronym or a proper noun without a dictionary.
            if word.isupper():
                raise ValueError(f'thinking word "{word}" reads as shouting, not sentence case')
        return cleaned


class SuggestThinkingWordsBody(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    prompt: str = Field(min_length=1, max_length=2000)


@router.post("/personas/suggest-thinking-words")
def suggest_persona_thinking_words(body: SuggestThinkingWordsBody) -> dict:
    """"Suggest with Atlas" in the persona editor: about sixteen thinking
    words in this persona's own voice, from its prompt, the same
    utility-model-completion shape `POST /suggest-tags` uses. Takes the name
    and prompt directly (not a saved persona) so this works for one not
    saved yet, same reasoning `POST /suggest-tags` gives for taking a
    draft's text rather than a saved `Entry`.
    """
    try:
        words = librarian.suggest_thinking_words(
            body.name, body.prompt, deps.get_model_manager(), deps.get_ollama()
        )
    except Exception:
        logging.getLogger("tessellate.personas").warning(
            "thinking-word suggestions failed", exc_info=True
        )
        words = []
    return {"thinking_words": words}


class DraftPersonaBody(BaseModel):
    words: str = Field(min_length=3, max_length=300)
    #: What the form holds: a name already typed is kept, and the voice there is not written again.
    name: str = Field(default="", max_length=40)
    current: str = Field(default="", max_length=2000)


@router.post("/personas/draft")
def draft_persona(body: DraftPersonaBody) -> dict:
    """"Draft with Atlas" in Settings, Personas: a name and a voice from a few words, for the form. Nothing is saved.
    With no model, or one that failed, `source` is "words": written from the words alone, and `reason` says why."""
    saved = deps.get_config().get_preference("personas", [])
    taken = [str(one.get("name", "")) for one in [*librarian.BUILTIN_PERSONAS, *saved]]
    return persona_draft.draft(
        body.words, body.name.strip(), body.current, taken, deps.get_model_manager(), deps.get_ollama()
    )


class DraftTemplateBody(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    description: str = Field(default="", max_length=200)
    current: str = Field(default="", max_length=2000)


@router.post("/templates/draft")
def draft_template(body: DraftTemplateBody) -> dict:
    """"Draft with Atlas" in Settings, Templates: a body from the name and
    the one line, or another take on the one in the box. A model that is
    down answers with an empty body and a reason, never an error page."""
    try:
        text = librarian.draft_template(
            body.name, body.description, body.current, deps.get_model_manager(), deps.get_ollama()
        )
    except Exception as exc:  # noqa: BLE001 - said in the panel, logged here
        logging.getLogger("tessellate.templates").warning("template draft failed", exc_info=True)
        return {"content": "", "reason": librarian.model_error_message(deps.get_model_manager().utility_model(), exc)}
    return {"content": text, "reason": "" if text else "The model wrote nothing. Try again."}


class CustomThemeItem(BaseModel):
    """One saved look: the appearance settings the browser would have applied.

    `values` is deliberately a free-form string map rather than a model with a
    field per setting. The appearance controls live entirely in the frontend
    and are the only thing that knows what a key means, pinning the list here
    would mean a saved theme could not carry a setting added later without a
    matching server change, for a value the server never reads.

    It is *bounded* rather than trusted: a cap on how many keys, and on how
    long each is, so a stored theme cannot become an arbitrary blob in the
    preferences file.
    """

    name: str = Field(min_length=1, max_length=30)
    values: dict[str, str] = Field(default_factory=dict)
    preset: str = Field(default="", max_length=40)

    @field_validator("values")
    @classmethod
    def _bounded(cls, values: dict) -> dict:
        if len(values) > 40:
            raise ValueError("a theme carries at most 40 settings")
        for key, value in values.items():
            if len(str(key)) > 40 or len(str(value)) > 200:
                raise ValueError("theme settings must be short strings")
        return values


class SkillInput(BaseModel):
    """One value a skill asks for before it runs (§21)."""

    name: str = Field(min_length=1, max_length=24)
    label: str = Field(default="", max_length=60)
    required: bool = True
    default: str = Field(default="", max_length=skills.MAX_INPUT_VALUE)


class SkillItem(BaseModel):
    """A named, repeatable job over the notebook (§21).

    `prompt` alone is the whole of a pre-rebuild skill, and still valid, the
    steps, tools and inputs are what make it a job rather than a saved
    sentence. The real rules live in `ai/skills.normalise`, which the route
    applies as well, so the tool path and the settings path can't drift.
    """

    name: str = Field(min_length=1, max_length=skills.MAX_NAME)
    prompt: str = Field(min_length=1, max_length=skills.MAX_PROMPT)
    description: str = Field(default="", max_length=skills.MAX_DESCRIPTION)
    # When this skill applies. What makes it findable by the model rather than
    # only by the person who remembered writing it (§33).
    when_to_use: str = Field(default="", max_length=skills.MAX_WHEN)
    steps: list[str] = Field(default_factory=list, max_length=skills.MAX_STEPS)
    tools: list[str] = Field(default_factory=list, max_length=skills.MAX_TOOLS)
    inputs: list[SkillInput] = Field(default_factory=list, max_length=skills.MAX_INPUTS)
    #: **The postcondition** (CHAT_PLAN decision 10b). Measured 2026-09-20,
    #: while building the editor's own control for it: a skill saved through
    #: Settings arrived here with its block and left without one, because a
    #: field this model does not declare is dropped before `normalise` ever
    #: sees it. So "the editor round-trips it" was true of the stored shape
    #: and not of the wire. Left as a loose dict on purpose: the rules are
    #: `skills.verify_spec`'s, which is the one place that knows the
    #: predicates and answers in a sentence the person can act on, and a
    #: second model here would be a second set of rules to drift from it.
    verify: dict | None = None
    # Pre-rebuild flag the UI still reads; derived on save from steps/tools.
    useTools: bool = False  # noqa: N815  # the stored key, kept for old skills


#: Names a browser still reports (Chromium says "Asia/Calcutta" for Kolkata),
#: stored as their current name; a tz database without the legacy links refuses them. Without this the
#: whole startup PUT, week start and season included, was refused in India (L914).
#: The longest one interface setting may be: a screen of custom CSS, or a character's every part. The browser's own
#: `UI_VALUE_MAX` (ai-tools.js) leaves a longer one out of its copy.
UI_VALUE_MAX = 4000

_LEGACY_ZONES = {
    "Asia/Calcutta": "Asia/Kolkata", "Asia/Katmandu": "Asia/Kathmandu", "Asia/Saigon": "Asia/Ho_Chi_Minh",
    "Asia/Rangoon": "Asia/Yangon", "Asia/Dacca": "Asia/Dhaka", "Asia/Thimbu": "Asia/Thimphu",
    "Europe/Kiev": "Europe/Kyiv", "America/Buenos_Aires": "America/Argentina/Buenos_Aires",
    "Atlantic/Faeroe": "Atlantic/Faroe", "Pacific/Truk": "Pacific/Chuuk",
}


class PreferencesBody(BaseModel):
    #: Settings to put back to "never set" (their default), which a value cannot
    #: say: Settings, Recent changes uses it to undo a first change (INBOX 898).
    unset: list[Annotated[str, Field(min_length=1, max_length=80)]] | None = Field(default=None, max_length=64)
    #: The ask-once question this write answers (the notice's buttons, or its switch in
    #: Settings). Only this sets `<question>_choice_made`: a switch arriving in a general
    #: write (a settings file, a restore) is not an answer (L-world-class-943).
    answered: Literal["update", "semantic"] | None = None
    recycle_bin_days: int | None = Field(default=None, ge=1, le=365)
    # 0 means "keep everything", which is the default, see
    # `autonomous.purge_old_conversations` for why this is opt-in rather than
    # on with a sensible number. `ge=0`, not `ge=1`, so switching it back off
    # is expressible.
    conversation_retention_days: int | None = Field(default=None, ge=0, le=3650)
    # Empty string resets to the default (data_dir/exports). Validated in
    # update_preferences (_validated_export_dir): must be an absolute,
    # existing, writable directory, checked at save time rather than at
    # export time when a bad path means a lost file.
    export_save_dir: str | None = Field(default=None, max_length=500)
    backup_copy_dir: str | None = Field(default=None, max_length=500)
    search_min_similarity: float | None = Field(default=None, ge=0, le=1)
    search_relative_z_margin: float | None = Field(default=None, ge=0, le=3)
    communication_style: Literal["friendly", "concise", "detailed"] | None = None
    #: The register the composer writes its connecting words in when no model
    #: answers (`ai/composer_tables.py`): plain and friendly, or formal.
    composer_voice: Literal["natural", "professional", "playful", "plain"] | None = None
    #: The long-form choice made at first run (L-documents-48): which surface New opens and the document style a person has
    #: not picked for themselves (the serif page). "notes" is short notes first, the default.
    writing_style: Literal["notes", "documents"] | None = None
    #: The first day of the week for the Statistics page: the person's pick,
    #: or "auto" to follow the locale the browser reports (`week_start_locale`,
    #: a Python weekday, 0 Monday to 6 Sunday).
    week_start: Literal["auto", "monday", "saturday", "sunday"] | None = None
    week_start_locale: int | None = Field(default=None, ge=0, le=6)
    #: The scheduled briefing written into Chat (`ai/briefing.py`): how often, and at what time of day.
    briefing_frequency: Literal["off", "daily", "weekdays", "weekly"] | None = None
    briefing_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    #: Whether `before:` in a search counts its own day (Q25); off by default.
    before_includes_day: bool | None = None
    #: The order a numeric date such as 3/4 is read in; "auto" follows the browser's region.
    date_order: Literal["auto", "day", "month"] | None = None
    #: A 12 or 24 hour clock everywhere; "auto" follows the browser's region.
    time_format: Literal["auto", "12", "24"] | None = None
    #: When reminders ring (`core/ring_times.py`).
    reminder_time: str | None = Field(default=None, pattern=ring_times.TIME_PATTERN)
    snooze_minutes: Literal[ring_times.SNOOZE_CHOICES] | None = None
    quiet_hours: str | None = Field(default=None, pattern=ring_times.QUIET_PATTERN)
    #: Which half of the year "summer" and "last winter" mean: the person's
    #: pick, or "auto" to follow the locale the browser reports (`season_locale`).
    season_hemisphere: Literal["auto", "north", "south"] | None = None
    #: "on my birthday" (reading.py `_known`): a real YYYY-MM-DD, or "" to clear.
    birthday: str | None = Field(default=None, max_length=10, pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    season_locale: str | None = Field(default=None, max_length=35)
    #: Settings, General, State or region (L-timeline-20): "AU-QLD", or "" for most states.
    holiday_region: str | None = Field(default=None, max_length=43, pattern=r"^([A-Z]{2}(-[^<>\x00-\x1f]{1,40})?)?$")
    #: Minutes of no use after which the search-by-meaning model is dropped from
    #: memory (decision 62; it loads again on the next search or save). 0 keeps it.
    embedder_idle_unload_minutes: int | None = Field(default=None, ge=0, le=1440)

    #: What Atlas volunteers past the answer (CHAT_PLAN decision 73).
    insight_level: Literal["off", "one", "all"] | None = None
    #: **The writing checker's own two settings.** Both belong on the server
    #: rather than in `localStorage`, and the reason is the same for each: a
    #: dictionary you have to rebuild when you clear your browser data is a
    #: dictionary nobody adds to, and a spelling variant that differs between
    #: the desktop shell and a browser tab is a checker that contradicts
    #: itself. Asked for directly: *"adding to dictionary (a way to manage that
    #: dictionary), auto correct spelling (us, uk spelling etc)"*.
    #:
    #: Bounded, because this is a list a client writes to freely: 2,000 words
    #: is far more than anyone adds by hand and small enough that the whole
    #: list can be sent to the editor on load, which is what lets the check run
    #: on every keystroke without a request.
    writing_dictionary: list[str] | None = Field(default=None, max_length=2000)
    #: `off` means "do not have an opinion about which side of the Atlantic
    #: this document is on", the honest default for a notebook that does not
    #: know who is writing in it.
    spelling_variant: Literal["auto", "off", "uk", "us", "au", "ca", "in"] | None = None
    #: The grammar checker (Harper, run in the browser; INBOX 401). On by
    #: default: it costs nothing until a prose document or note box is open,
    #: and nothing on the main thread even then.
    grammar_check: bool | None = None
    #: Curly quotes and a dash from two hyphens as you type in a prose
    #: document (the autofill ask, 2026-09-24). Off by default: software that
    #: changes what was typed without being asked is the thing people turn off
    #: first, so this one asks.
    smart_punctuation: bool | None = None
    #: Documents offer to turn a named note or document into a link (VC5), and
    #: the names the writer put away with "Never offer a link to this name".
    #: The list is bounded because a client writes to it freely.
    link_offers: bool | None = None
    #: Harper's lint kinds the person turned off, by group (L333): the Checks sheet.
    prose_kinds_off: list[Literal["style", "punctuation", "capitalization", "wording"]] | None = Field(default=None, max_length=4)
    check_link_text: bool | None = None
    #: Answers drop persona voice (L161 c): the app's own persona answers, whichever is active.
    personas_off: bool | None = None
    #: L-chat-17 (CHAT_PLAN item 11): the greeting, the today line and the
    #: companion's remarks speak about the notes; off, they say a plain line.
    personal_wording: bool | None = None
    link_offer_ignored: list[Annotated[str, Field(max_length=200)]] | None = Field(default=None, max_length=500)
    #: L-documents-314: the word-suggestion ranker's own weights (documents-complete.js), one small
    #: number per lowercase word, learned on this device from suggestions taken, skipped and undone.
    word_tune: dict[Annotated[str, Field(max_length=40)], Annotated[float, Field(ge=-4, le=4)]] | None = Field(default=None, max_length=300)
    #: Autocorrect in the note boxes, the chat and Ask composers and the
    #: titles (Brief 94, autocorrect.js). On by default, unlike the line above:
    #: it changes only strings that are not words, says so, and puts each back
    #: with one key.
    autocorrect: bool | None = None
    # Display name for the dashboard greeting (empty string clears it).
    display_name: str | None = Field(default=None, max_length=60)
    # Optional context about the user for the librarian.
    # profile_enabled is the opt-out switch; the delete button in the UI
    # simply saves an empty string.
    user_profile: str | None = Field(default=None, max_length=2000)
    profile_enabled: bool | None = None
    # Capture templates: user-defined prefills for the note box.
    custom_templates: list[TemplateItem] | None = Field(default=None, max_length=20)
    style_sets: list[StyleSetItem] | None = Field(default=None, max_length=20)
    # Personas: custom system prompts + which one is active.
    personas: list[PersonaItem] | None = Field(default=None, max_length=20)
    #: Writing guides, the person's own and edited built-ins (L-chat-842, `ai/writing_guides.py`).
    writing_guides: list[GuideItem] | None = Field(default=None, max_length=MAX_GUIDES)
    active_persona: str | None = Field(default=None, max_length=40)
    # Independent override for just the dashboard greeting, empty clears it
    # back to "same as active_persona", the same clear-with-empty-string
    # convention display_name above already uses.
    dashboard_persona: str | None = Field(default=None, max_length=40)
    # Saved appearance looks. Server-side rather than in the browser because a
    # theme someone built by hand is a thing they would be upset to lose to a
    # cleared cache: and here it rides along in the daily backup too.
    custom_themes: list[CustomThemeItem] | None = Field(default=None, max_length=20)
    # Dashboard layout: widget order + hidden widgets.
    dashboard_layout: "DashboardLayout | None" = None
    #: The dashboard's Quick access tiles, in order: stable ids (the five
    #: defaults' names, or `tab:x` / `reveal:x` for a command from the
    #: catalogue), at most `QUICK_ACCESS_MAX`. `[]` is "never arranged", the
    #: same convention `dashboard_layout` uses, so Reset writes `[]` and the
    #: frontend falls back to its default five. Declared here because a field
    #: Pydantic does not know about is silently dropped.
    dashboard_quick_access: list[str] | None = Field(default=None, max_length=32)
    #: A highlight per Quick access tile, tile id to a key (INBOX 589): one of
    #: the category palette's twelve, "accent", or "none". A tile with no entry
    #: takes its position's default (the first is the accent, the rest plain),
    #: so `{}` is "never chosen". Cleaned by `_validated_quick_tints`.
    dashboard_quick_tints: dict[str, object] | None = None
    #: The dashboard hero's clock and text look, choice name to value; only
    #: what differs from the default is stored, so `{}` is the look it came
    #: with. Cleaned by `_validated_hero_look`.
    dashboard_hero: dict[str, object] | None = None
    # User-defined skills, and whether the chat AI may use tools.
    skills: list[SkillItem] | None = Field(default=None, max_length=30)
    tools_enabled: bool | None = None
    # The local-AI lock (§33). On by default; see core.config.
    local_only_ai: bool | None = None
    # The master offline lock (core/egress.py): refuses every connection past this network.
    offline_lock: bool | None = None
    # Which tools each turn is offered: "auto" reads the question and sends
    # what it plausibly needs (§11a: the schemas are most of the per-round
    # cost); "all" sends the whole registry, as it always did.
    tool_focus: Literal["auto", "all"] | None = None
    #: Small-model mode for skill runs: each step is offered only the tools its
    #: own contract names, plus a worked example of the call. "auto" decides
    #: from the chat model's name (see `model_manager.parameter_count`, which
    #: answers "no idea" for a name with no size in it, and no idea means
    #: off). Declared here for the reason the comments above give: a field
    #: Pydantic does not know about is silently dropped, so a setting that is
    #: never declared is a switch that never saves.
    small_model_mode: Literal["auto", "on", "off"] | None = None
    #: **What one skill run may spend** (Brief 13). A run is many turns and
    #: every one of them starts its own fresh round allowance, so the only
    #: bound on a run that goes wrong used to be how long the person was
    #: willing to watch it. Zero in either field means "no limit on this one",
    #: which is a real answer for a ten-step audit over four thousand notes on
    #: hardware somebody is happy to give an hour to.
    run_budget_tokens: int | None = Field(default=None, ge=0)
    run_budget_seconds: int | None = Field(default=None, ge=0)
    # One of the two features that can go online, off unless the user opts in.
    # The other is `update_check_enabled` below. Counted, not assumed: see
    # `tests/test_offline_promise.py`, which fails if a third appears and the
    # copy still says two.
    web_search_enabled: bool | None = None
    web_store_enabled: bool | None = None
    web_browser_reads: bool | None = None
    power_animations_battery: bool | None = None
    quick_capture_hotkey: str | None = None
    quick_capture_hotkey_on: bool | None = None
    power_animations_mains: bool | None = None
    power_art_battery: bool | None = None
    power_art_mains: bool | None = None
    power_jobs_battery: bool | None = None
    power_jobs_mains: bool | None = None
    power_warmup_battery: bool | None = None
    power_warmup_mains: bool | None = None
    web_search_expand: bool | None = None
    # Q22 (audit 1028 K13): whether an outside MCP client may change notes.
    mcp_writes_enabled: bool | None = None
    # The other opt-in network call (Settings -> About): see core.config.
    update_check_enabled: bool | None = None
    # Separate switch: "notify me" vs. "download and run the installer
    # without asking each time", see core.config's own comment.
    auto_update_enabled: bool | None = None
    show_update_bar: bool | None = None
    update_channel: Literal["stable", "main"] | None = None
    update_beta: bool | None = None
    searxng_autostart: bool | None = None
    # Whether the app may install search by meaning itself: see core.config.
    semantic_auto_install: bool | None = None
    search_rerank_enabled: bool | None = None
    #: Past a week the seven-day cap ends a session first (L-general-122: 100000000 was taken).
    session_idle_ttl_minutes: int | None = Field(default=None, ge=1, le=7 * 24 * 60)
    private_space_idle_minutes: int | None = Field(default=None, ge=1, le=240)
    # The desktop launcher's console window: see core.config's own comment.
    show_console_on_startup: bool | None = None
    # Whether the first-run Dev-view/User-view prompt has already been
    # shown. Missing from this model entirely was its own bug: a PUT for a
    # field Pydantic doesn't know about is silently dropped rather than
    # rejected, so the prompt would have recorded nothing and reappeared on
    # every single launch: caught live, before this ever shipped, by the
    # same round of testing that found show_console_on_startup missing from
    # GET /preferences.
    console_view_intro_seen: bool | None = None
    #: Whether the desktop window's X button hides to the tray (default) or
    #: quits. Declared here for the reason the comment above gives: a field
    #: Pydantic does not know about is silently dropped, so a setting that is
    #: never declared is a switch that never saves.
    close_to_tray: bool | None = None
    #: Whether a second desktop launch opens another window onto the running
    #: server rather than bringing the running window forward. Read by
    #: __main__.py before any window opens (core/instance_lock.py).
    new_window_on_launch: bool | None = None
    #: The corner companion in a window of its own while the app window is in
    #: the tray (core/desk_companion.py). Off until turned on.
    desktop_companion: bool | None = None
    #: The person's own face: a shuffle and per-part overrides (AvatarStyle).
    avatar_style: AvatarStyle | None = None
    #: Which status-bar slots the user has switched off. **The list of what is
    #: hidden, not what is shown**, see `STATUS_SLOTS` in spaces-find.js: a slot added
    #: in a later version then appears by default for everyone, instead of
    #: being invisible to every user who ever opened that settings screen.
    status_bar_hidden: list[str] | None = None
    #: Opt-in, unlike status_bar_hidden above: a clock is not one of the
    #: permanent landmarks STATUS_SLOTS lists, so it defaults to off rather
    #: than appearing for everyone the moment this shipped. Asked for
    #: directly ("show the current time in the status bar").
    status_bar_clock: bool | None = None
    #: One-shot: the tray balloon explaining where the window went has been
    #: shown. Written by the launcher, not the browser, but declared so the
    #: value round-trips rather than being dropped by a later PUT.
    tray_hide_explained: bool | None = None

    #: The context window the user set by hand, per model, keyed by the model
    #: name exactly as the picker shows it. Asked for directly (INBOX 77): "the
    #: window itself should be manageable by the user and auto when set". A
    #: model with no entry, or an entry of null, is on auto: the app reads the
    #: window from the model file or the server's own catalog, which is what it
    #: has always done.
    #:
    #: Declared here for the reason half the comments in this class give: a
    #: field Pydantic does not know about is dropped without complaint, so an
    #: undeclared setting is a control that looks saved and is not.
    model_context_windows: dict[str, int | None] | None = None

    #: The person's own rates and the European Central Bank's, laid over the built-in table:
    #: units of each currency to one US dollar (the shape is by `RATES_PREFERENCE`,
    #: ai/currency_rates.py). Empty is the built-in table.
    currency_rates: dict | None = None

    # Optional self-hosted SearXNG instance; empty string = use DuckDuckGo.
    searxng_url: str | None = Field(default=None, max_length=200)
    # Which engine answers: "auto" | "searxng" | "duckduckgo". Validated
    # rather than free text, so a bad value is rejected at the door instead of
    # sitting in preferences quietly meaning "auto" forever.
    search_provider: str | None = None
    # "Remember what I chose" for the Quick/Normal/Detailed response-mode
    # picker (setResponseMode in app.js): was never declared here at all,
    # so the PUT it fires on every change returned 200 while silently
    # dropping the value; the dropdown looked like it saved (it updates its
    # own <select> client-side regardless) but reverted to presets.DEFAULT_MODE
    # on the very next reload.
    response_mode: str | None = None
    # Autonomous Tasks settings. These were declared twice, once here with
    # bare types and once above with the validated ones, and Pydantic silently
    # keeps the last definition, so the bounds below were the only ones that
    # ever applied. One copy, the validated one.
    autonomous_tasks_enabled: bool | None = None
    auto_tag_enabled: bool | None = None
    auto_link_enabled: bool | None = None
    auto_dedupe_enabled: bool | None = None
    # ROADMAP.md item 31's stale/orphaned-note review. Missing from here was
    # the same shape of bug Tier 1 item 4a already found and fixed for eight
    # other preferences: the Settings checkbox (#pref-auto-stale-review)
    # calls setPreference exactly like its tag/link/dedupe siblings, but
    # Pydantic silently drops any key this model doesn't declare: so every
    # PUT that turned the toggle on was a no-op the whole time, and the
    # autonomous pass could never actually pick up any candidates no matter
    # what the checkbox showed.
    auto_stale_review_enabled: bool | None = None
    #: L584: the scheduled Check what it learned (Settings, Learned from your notes).
    learned_audit_enabled: bool | None = None
    #: ANALYSIS.md §60 item 2. Declared here as well as in the response and
    #: `settings_apply._AUTONOMOUS_PREFS`: the comment above this block records what
    #: happens when it is not: Pydantic drops the key, every PUT that turns it
    #: on is a silent no-op, and the checkbox shows a state the backend never
    #: had.
    auto_capture_enabled: bool | None = None
    autonomous_tasks_interval_hours: int | None = Field(default=None, ge=1, le=168)
    autonomous_tasks_model: str | None = Field(default=None, max_length=100)
    filing_wait_seconds: int | None = Field(default=None, ge=5, le=60)
    #: **Four filing and image switches Settings has always shown and never
    #: saved** (found 2026-10-04 with INBOX 509): they were missing here, so
    #: pydantic dropped them on the way in and the checkbox snapped back on
    #: the next load. `tests/test_preferences_roundtrip.py` now compares
    #: every key the frontend sends with this body.
    ai_first_filing: bool | None = None
    #: WORLD_CLASS 23, decision 6: health, money, relationships, the law and
    #: identity are suggested, not filed, unless this is on.
    auto_file_sensitive: bool | None = None
    #: L-general-599: `{topic: category}`, the held topics the person lets file themselves.
    sensitive_filing: dict[str, str] | None = Field(default=None, max_length=60)
    #: The owner, 2026-11-11: a filing under `lexical_hold.UNSURE_LINE` is
    #: not applied; the capture offers the top choices instead. Off by default.
    ask_when_unsure: bool | None = None
    #: INBOX 1695 (Q30): a new note is sealed from its first write; off by default.
    new_notes_private: bool | None = None
    #: WORLD_CLASS_PLAN section 17 row 3 (`librarian.FILING_STYLES`).
    filing_style: Literal["topic", "project", "time"] | None = None
    #: An icon for a category nobody gave one (`entry/category_icons.py`).
    category_icons_auto: bool | None = None
    background_filing: bool | None = None
    auto_caption_images: bool | None = None
    auto_read_image_text: bool | None = None
    #: L-documents-256: a pasted or dropped picture is filed in the Library (off: private to its document or chat).
    file_pasted_pictures: bool | None = None
    #: INBOX 509: the search model loads at launch (the first note files at
    #: once) or on first use (a lighter start; the first note waits for it).
    warm_search_model_at_launch: bool | None = None
    #: Decision 62: the search model goes after an idle hour (default on).
    battery_efficient_mode: bool | None = None
    smart_model_routing_enabled: bool | None = None
    pick_model_by_task: bool | None = None
    # Asked directly: a way to quiet toasts and the notifications panel for
    # background jobs, agent runs and general activity while a due reminder
    # still gets through either way.
    notifications_muted_except_reminders: bool | None = None
    #: Where the AI's own activity is announced: "toasts" (a passing notice
    #: *and* a row in the notifications centre, the behaviour this app has
    #: always had) or "centre" (the row only).
    #:
    #: Asked for directly: *"make an option for agent activity notifications to
    #: be hidden and not show up as toast notifications but somewhere else."*
    #: Distinct from `notifications_muted_except_reminders`, which is a
    #: blanket mute that also stops the row being recorded, this is about
    #: *where* an activity notice lands, not whether it happens.
    agent_activity_notices: str | None = Field(default=None, pattern="^(toasts|centre)$")
    # Agent tools the user has switched off (by tool name).
    #: Room for every tool and the ones still to come: the cap was 50 while the
    #: catalogue was already 58, so the 51st switch in Settings was refused.
    disabled_tools: list[str] | None = Field(default=None, max_length=300)
    # Which faster-whisper model size the dictation buttons load. Read by
    # `routes_voice.py` since the feature shipped; nothing ever let a user set
    # it, so every install has silently run "base" regardless of the box's
    # speed or the length of what's being dictated.
    voice_model: Literal["tiny", "base", "small", "medium"] | None = None
    #: Brief 87 step 2: Whisper's options (ai/voice.py `options_from`).
    voice_skip_silence: bool | None = None
    #: "" detects the language; the codes are `voice.LANGUAGES`.
    voice_language: Literal[
        "", "en", "es", "fr", "de", "it", "pt", "nl", "pl", "sv", "da", "no", "fi",
        "ru", "uk", "tr", "ar", "hi", "ja", "zh", "ko",
    ] | None = None
    voice_vocabulary: str | None = Field(default=None, max_length=200)
    # The user's IANA timezone, reported by the browser at startup. Anything
    # the AI reasons about in time ("in 10 minutes", "tomorrow at 9") is
    # resolved against this, because the server may be running in UTC while
    # the person is not. Validated on the way in, an unknown zone name would
    # otherwise sit in preferences and silently fall back forever.
    timezone: str | None = Field(default=None, max_length=64)
    # The interface's own local state, theme, palette, corner rounding,
    # whether onboarding has been seen (§35E). A flat map of short strings,
    # deliberately: this is the browser's `localStorage` mirrored so that a
    # shell which does not persist it still remembers. Validated for *shape*
    # rather than for meaning, the keys are the frontend's business and it
    # would be worse to have the server reject a setting the UI has just added
    # than to store a key nobody reads.
    ui_state: dict[str, str] | None = None

    @field_validator("display_name")
    @classmethod
    def _plain_display_name(cls, value: str | None) -> str | None:
        """A name, not markup: angle brackets and control characters go, and
        runs of space close up. `<img src=x> Ada` showed as that in the
        greeting and the Profile heading (audit 1030 Y9)."""
        if value is None:
            return value
        return " ".join(re.sub(r"[<>\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", " ", value).split())

    @field_validator("ui_state")
    @classmethod
    def _small_ui_state(cls, value: dict | None) -> dict | None:
        """A bounded map. Nothing here should ever be large, and a preference
        file that can be grown without limit from the browser is a way to fill
        a disk."""
        if value is None:
            return value
        if len(value) > 80:
            raise ValueError("Too many interface settings")
        for key, item in value.items():
            if len(str(key)) > 40 or len(str(item)) > UI_VALUE_MAX:
                raise ValueError(f"Interface setting {key!r} is too long")
        return value

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str | None) -> str | None:
        if not value:
            return value
        # Canonicalised whether or not this tz database still has the legacy
        # link, so a stored zone is one name on every machine.
        value = _LEGACY_ZONES.get(value, value)
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"Unknown timezone {value!r}") from exc
        return value

    @field_validator("search_provider")
    @classmethod
    def _known_provider(cls, value: str | None) -> str | None:
        """Rejected at the door rather than normalised away, so a UI sending
        the wrong name finds out instead of silently getting "auto"."""
        if value is None:
            return value
        if value not in websearch.PROVIDERS:
            raise ValueError(
                f"Unknown search provider {value!r}: expected one of "
                + ", ".join(sorted(websearch.PROVIDERS))
            )
        return value

    @field_validator("response_mode")
    @classmethod
    def _known_response_mode(cls, value: str | None) -> str | None:
        """Same reasoning as `_known_provider` above: `_resolve_mode` would
        happily fall back to the default for a bad value at read time, which
        is right for a value already sitting in storage, but rejecting a
        bad one at the door means the picker finds out immediately rather
        than saving a typo that silently never takes effect."""
        if value is None:
            return value
        if value not in presets.MODES:
            raise ValueError(
                f"Unknown response mode {value!r}: expected one of "
                + ", ".join(sorted(presets.MODES))
            )
        return value

    # Named filters the user has saved from the Notes tab.
    saved_searches: list["SavedSearch"] | None = Field(default=None, max_length=30)
    # Named searches from the search box, its rows in the Notes sidebar
    # (search.js): the box searches every kind, a saved filter only notes.
    saved_finds: list["SavedSearch"] | None = Field(default=None, max_length=30)


class SavedSearch(BaseModel):
    """A named filter, e.g. {"name": "This week's work", "query": "tag:work"}."""

    name: str = Field(min_length=1, max_length=40)
    query: str = Field(min_length=1, max_length=200)


#: **The cap has to be bigger than the catalogue, and it was not.**
#:
#: Found by measuring, not by reading: reordering a widget on the dashboard
#: produced `PUT /preferences 422` and nothing moved. `order` carries *every*
#: widget, visible and hidden, and the dashboard has grown past twenty of
#: them, so every save of a full layout was rejected outright. Nothing in the
#: UI said so (`saveDashLayout` swallows the failure to keep a dead preference
#: from breaking the page), which is why "a better way to manage and rearrange
#: widgets" was reported as a design problem: rearranging did not persist at
#: all.
#:
#: 64 rather than "the current number of widgets": a bound exists here to stop
#: a malformed request storing an unbounded list, not to enforce the
#: catalogue's size: and a limit that has to be raised every time a widget is
#: added is a limit that will be forgotten again. `tests/test_dashboard_layout_cap.py`
#: fails the build if the catalogue ever approaches it.
DASHBOARD_LAYOUT_MAX = 64


class DashboardLayout(BaseModel):
    order: list[str] = Field(default_factory=list, max_length=DASHBOARD_LAYOUT_MAX)
    hidden: list[str] = Field(default_factory=list, max_length=DASHBOARD_LAYOUT_MAX)
    # Widgets the user has set to span two grid columns.
    wide: list[str] = Field(default_factory=list, max_length=DASHBOARD_LAYOUT_MAX)
    # Widgets the user has set back to one column. Separate from `wide`
    # because an empty `wide` reads as "never chosen" and brings the default
    # wide widgets back: the heatmap's Narrow, the only default, undid itself.
    narrow: list[str] = Field(default_factory=list, max_length=DASHBOARD_LAYOUT_MAX)
    # Widgets the person moved: use never reorders these (L-general-2323).
    locked: list[str] = Field(default_factory=list, max_length=DASHBOARD_LAYOUT_MAX)
    # Older layouts stored the same thing as {"stats": "wide"}. Kept so a
    # layout saved before the switch still loads; the frontend folds it into
    # `wide` and writes the list form back on the next save.
    sizes: dict[str, str] = Field(default_factory=dict)
    # The column each card was dragged or moved to, from 0 (owner 2026-12-13: "I cant move widgets to the
    # other row??"). Eight is past any grid's column count; a column that no longer fits falls back.
    columns: dict[str, Annotated[int, Field(ge=0, le=7)]] = Field(default_factory=dict, max_length=DASHBOARD_LAYOUT_MAX)


@router.get("/preferences")
def get_preferences() -> dict:
    return _preferences_from(deps.get_config())


#: A config that never saved a preference: the install's defaults
#: (`config.default_preferences`) under the fallbacks `_preferences_from` reads
#: with, so Settings' reset (GET /preferences/defaults) can never disagree with
#: what a fresh notebook is given.
class _FreshConfig:
    def __init__(self) -> None:
        self._prefs = default_preferences()

    def get_preference(self, key: str, default: object = None) -> object:
        return self._prefs.get(key, default)


def _prefs_notebook(config) -> dict:
    """Filing, search, writing, dates and the account's display settings."""
    return {
        "recycle_bin_days": config.get_preference("recycle_bin_days", 30),
        "ai_first_filing": config.get_preference("ai_first_filing", True),
        "auto_file_sensitive": config.get_preference("auto_file_sensitive", False),
        "sensitive_filing": config.get_preference("sensitive_filing", None) or {},
        "ask_when_unsure": config.get_preference("ask_when_unsure", False),
        "new_notes_private": config.get_preference("new_notes_private", False),
        "filing_style": config.get_preference("filing_style", "topic"),
        "background_filing": config.get_preference("background_filing", True),
        "category_icons_auto": config.get_preference("category_icons_auto", True),
        "auto_caption_images": config.get_preference("auto_caption_images", True),
        "auto_read_image_text": config.get_preference("auto_read_image_text", True),
        "file_pasted_pictures": config.get_preference("file_pasted_pictures", False),
        "filing_wait_seconds": config.get_preference("filing_wait_seconds", None),
        "warm_search_model_at_launch": config.get_preference("warm_search_model_at_launch", True),
        "conversation_retention_days": config.get_preference("conversation_retention_days", 0),
        "export_save_dir": config.get_preference("export_save_dir", ""),
        "backup_copy_dir": config.get_preference("backup_copy_dir", ""),
        "search_min_similarity": config.get_preference("search_min_similarity", 0.25),
        "search_relative_z_margin": config.get_preference("search_relative_z_margin", 0.5),
        "communication_style": config.get_preference("communication_style", "friendly"),
        "composer_voice": config.get_preference("composer_voice", "natural"),
        "writing_style": config.get_preference("writing_style", "notes"),
        "week_start": config.get_preference("week_start", "auto"),
        "week_start_locale": config.get_preference("week_start_locale", 0),
        #: Read only: what each "automatic" comes to, so Settings can say it.
        "locale_reads": {
            "week_start": config.get_preference("week_start_locale", 0),
            **recognise.locale_reads(str(config.get_preference("season_locale", "") or "")),
        },
        "briefing_frequency": config.get_preference("briefing_frequency", "off"),
        "briefing_time": config.get_preference("briefing_time", "08:00"),
        "before_includes_day": config.get_preference("before_includes_day", False),
        "date_order": config.get_preference("date_order", "auto"),
        "time_format": config.get_preference("time_format", "auto"),
        "reminder_time": config.get_preference("reminder_time", ""),
        "snooze_minutes": config.get_preference("snooze_minutes", 10),
        "quiet_hours": config.get_preference("quiet_hours", ""),
        "season_hemisphere": config.get_preference("season_hemisphere", "auto"),
        "birthday": config.get_preference("birthday", ""),
        "season_locale": config.get_preference("season_locale", ""),
        "holiday_region": config.get_preference("holiday_region", ""),
        "embedder_idle_unload_minutes": config.get_preference("embedder_idle_unload_minutes", 60),
        "insight_level": config.get_preference("insight_level", "one"),
        "writing_dictionary": config.get_preference("writing_dictionary", []),
        "spelling_variant": config.get_preference("spelling_variant", "auto"),
        "grammar_check": config.get_preference("grammar_check", True),
        "smart_punctuation": config.get_preference("smart_punctuation", False),
        "link_offers": config.get_preference("link_offers", True),
        "prose_kinds_off": config.get_preference("prose_kinds_off", []),
        "check_link_text": config.get_preference("check_link_text", False),
        "personas_off": config.get_preference("personas_off", False),
        "personal_wording": config.get_preference("personal_wording", True),
        "link_offer_ignored": config.get_preference("link_offer_ignored", []),
        #: null while Adapt to me is off: nothing ranks by it and nothing more is learned.
        "word_tune": config.get_preference("word_tune", {}) if config.get_preference("adapt_to_me", True) else None,
        "autocorrect": config.get_preference("autocorrect", True),
        "display_name": config.get_preference("display_name", ""),
        #: Echoed so Settings can draw the boxes with what is in them rather
        #: than empty, which is the bug this file's other comments keep
        #: recording: a preference that saves and does not come back reads as
        #: one that did not save.
        "model_context_windows": config.get_preference("model_context_windows", {}),
        "currency_rates": config.get_preference("currency_rates", {}),
        # Saved correctly and honoured correctly (routes_auth.py's three
        # idle-timeout checks all read it) but never once echoed back here, 
        # the same shape of bug Tier 1 item 4a already fixed for eight other
        # preferences. Settings, Account's timeout field showed its HTML
        # default on every reload no matter what had actually been saved and
        # was actually in effect, which reads as "my setting didn't save."
        "session_idle_ttl_minutes": config.get_preference("session_idle_ttl_minutes", 720),
        "private_space_idle_minutes": config.get_preference("private_space_idle_minutes", 10),
    }


def _prefs_profile_and_ai(config) -> dict:
    """The profile, personas, dashboard, tools and run budget."""
    return {
        "user_profile": config.get_preference("user_profile", ""),
        "profile_enabled": config.get_preference("profile_enabled", False),
        "custom_templates": config.get_preference("custom_templates", []),
        "style_sets": config.get_preference("style_sets", []),
        "personas": config.get_preference("personas", []),
        "writing_guides": config.get_preference("writing_guides", []),
        "custom_themes": config.get_preference("custom_themes", []),
        "active_persona": config.get_preference("active_persona", "Atlas"),
        "dashboard_persona": config.get_preference("dashboard_persona", ""),
        "dashboard_layout": config.get_preference(
            "dashboard_layout", {"order": [], "hidden": []}
        ),
        "dashboard_quick_access": config.get_preference("dashboard_quick_access", []),
        "dashboard_quick_tints": config.get_preference("dashboard_quick_tints", {}),
        "dashboard_hero": config.get_preference("dashboard_hero", {}),
        "skills": config.get_preference("skills", []),
        "tools_enabled": config.get_preference("tools_enabled", True),
        "local_only_ai": config.get_preference("local_only_ai", True),
        "offline_lock": config.get_preference("offline_lock", False),
        "tool_focus": config.get_preference("tool_focus", "auto"),
        "small_model_mode": config.get_preference("small_model_mode", "auto"),
        "run_budget_tokens": config.get_preference(
            "run_budget_tokens", run_budget.DEFAULT_TOKENS
        ),
        "run_budget_seconds": config.get_preference(
            "run_budget_seconds", run_budget.DEFAULT_SECONDS
        ),
    }


def _prefs_web_updates_voice(config) -> dict:
    """Web search, updates, semantic search, voice and saved searches."""
    return {
        "web_search_enabled": config.get_preference("web_search_enabled", False),
        "web_store_enabled": config.get_preference("web_store_enabled", True),
        "web_browser_reads": config.get_preference("web_browser_reads", False),
        "power_animations_battery": config.get_preference("power_animations_battery", True),
        "quick_capture_hotkey": config.get_preference("quick_capture_hotkey", hotkey.DEFAULT),
        "quick_capture_hotkey_on": config.get_preference("quick_capture_hotkey_on", True),
        "power_animations_mains": config.get_preference("power_animations_mains", True),
        "power_art_battery": config.get_preference("power_art_battery", True),
        "power_art_mains": config.get_preference("power_art_mains", True),
        "power_jobs_battery": config.get_preference("power_jobs_battery", True),
        "power_jobs_mains": config.get_preference("power_jobs_mains", True),
        "power_warmup_battery": config.get_preference("power_warmup_battery", True),
        "power_warmup_mains": config.get_preference("power_warmup_mains", True),
        "web_search_expand": config.get_preference("web_search_expand", False) is True,
        "update_check_enabled": config.get_preference("update_check_enabled", False),
        "auto_update_enabled": config.get_preference("auto_update_enabled", False),
        "show_update_bar": config.get_preference("show_update_bar", True),
        "update_choice_made": config.get_preference("update_choice_made", False) is True,
        "update_channel": config.get_preference("update_channel", "stable"),
        "update_beta": config.get_preference("update_beta", False) is True,
        "searxng_url": config.get_preference("searxng_url", ""),
        "searxng_autostart": config.get_preference("searxng_autostart", False),
        "semantic_auto_install": config.get_preference("semantic_auto_install", False),
        "search_rerank_enabled": config.get_preference("search_rerank_enabled", False) is True,
        "semantic_choice_made": config.get_preference("semantic_choice_made", False) is True,
        #: The old engine's copy of the model is here, the new one's is not:
        #: the welcome card's question says the engine moved (semantic-notice.js).
        "semantic_engine_moved": (
            None if config.get_preference("semantic_choice_made", False) else deps.get_model_manager().semantic_engine_moved()
        ),
        "search_provider": websearch.normalise_provider(
            config.get_preference("search_provider", websearch.DEFAULT_PROVIDER)
        ),
        "response_mode": config.get_preference("response_mode", presets.DEFAULT_MODE),
        "disabled_tools": config.get_preference("disabled_tools", []),
        "voice_model": config.get_preference("voice_model", "base"),
        "voice_skip_silence": config.get_preference("voice_skip_silence", True),
        "voice_language": config.get_preference("voice_language", ""),
        "voice_vocabulary": config.get_preference("voice_vocabulary", ""),
        "saved_searches": config.get_preference("saved_searches", []),
        "saved_finds": config.get_preference("saved_finds", []),
    }


def _prefs_interface_and_desktop(config) -> dict:
    """What the interface keeps, the autonomous loop and the desktop shell."""
    return {
        # Echoed back so the browser can tell whether the zone it just
        # detected is already the stored one, and skip a pointless write on
        # every startup.
        "timezone": config.get_preference("timezone", ""),
        # Everything the interface keeps in localStorage, the theme, the
        # palette, corner rounding, whether onboarding has been seen (§35E).
        #
        # **Reported as two bugs and it is one:** *"the theme resets to default
        # on every start"* and *"onboarding shows every time"*. Both were kept
        # in localStorage and nowhere else, and the desktop shell does not
        # reliably persist it: pywebview is a different browser with its own
        # profile, and if that profile is not stable across launches then every
        # setting stored there is a setting the app forgets.
        #
        # The browser still writes localStorage first: it is synchronous, it
        # works with the server unreachable, and it is what every existing
        # `appearancePref` read already goes through. This is the copy that
        # survives, seeded back on first load when the local one is empty.
        "ui_state": config.get_preference("ui_state", {}),
        # Reported (indirectly, this session): a preference that saves
        # correctly and is honoured correctly, `autonomous.py` and
        # `model_manager.py` both read these straight from storage, but
        # this response never echoed any of them back, so every Settings
        # checkbox bound to one of these showed unchecked again the moment
        # the page reloaded or the panel reopened, regardless of what was
        # actually saved. Defaults match the ones each reader already uses,
        # so a profile that never touched these sees the same value the
        # backend would have assumed anyway.
        "autonomous_tasks_enabled": config.get_preference("autonomous_tasks_enabled", False),
        "auto_tag_enabled": config.get_preference("auto_tag_enabled", True),
        "auto_link_enabled": config.get_preference("auto_link_enabled", True),
        "auto_dedupe_enabled": config.get_preference("auto_dedupe_enabled", True),
        "auto_stale_review_enabled": config.get_preference("auto_stale_review_enabled", False),
        "learned_audit_enabled": config.get_preference("learned_audit_enabled", True),
        "auto_capture_enabled": config.get_preference("auto_capture_enabled", False),
        "mcp_writes_enabled": config.get_preference("mcp_writes_enabled", False),
        "autonomous_tasks_interval_hours": config.get_preference(
            "autonomous_tasks_interval_hours", 6
        ),
        "autonomous_tasks_model": config.get_preference("autonomous_tasks_model", ""),
        "battery_efficient_mode": config.get_preference("battery_efficient_mode", False),
        "smart_model_routing_enabled": config.get_preference(
            "smart_model_routing_enabled", True
        ),
        "pick_model_by_task": config.get_preference("pick_model_by_task", False),
        "notifications_muted_except_reminders": config.get_preference(
            "notifications_muted_except_reminders", False
        ),
        "agent_activity_notices": config.get_preference("agent_activity_notices", "toasts"),
        # Same shape of bug as the autonomous-prefs block above, on the same
        # checkbox this session already restyled: PUT /preferences has always
        # accepted show_console_on_startup (PreferencesBody's own field), but
        # this response never echoed it back, so prefsCache.show_console_
        # on_startup was always undefined, the Settings checkbox always
        # rendered unchecked regardless of what was actually saved, and the
        # first-run Dev-view/User-view intro (console_view_intro_seen, gated
        # on this same response) would have shown on every single launch.
        "show_console_on_startup": config.get_preference("show_console_on_startup", True),
        "console_view_intro_seen": config.get_preference("console_view_intro_seen", False),
        # Default True, matching `_on_closing` in __main__.py: the two must
        # agree or the checkbox shows the opposite of what the window does.
        "close_to_tray": config.get_preference("close_to_tray", True),
        # Default False, matching `_run_desktop` in __main__.py.
        "new_window_on_launch": config.get_preference("new_window_on_launch", False),
        "desktop_companion": config.get_preference("desktop_companion", False),
        "avatar_style": _clean_avatar_style(config.get_preference("avatar_style", {})),
        "status_bar_hidden": config.get_preference("status_bar_hidden", []),
        "status_bar_clock": config.get_preference("status_bar_clock", False),
    }


def _preferences_from(config) -> dict:
    return {
        **_prefs_notebook(config),
        **_prefs_profile_and_ai(config),
        **_prefs_web_updates_voice(config),
        **_prefs_interface_and_desktop(config),
    }


#: Preferences that point this computer somewhere, start or install
#: something on it, let it go online, or change how its own window behaves.
#: Another device may move one only the safe way (the value given), or not at
#: all (None): the owner, 2026-10-11, "I need maximum trust ... proper
#: security for the lan". `searxng_url` aims this computer at any address on
#: its own network; `export_save_dir` picks where files land on its disk;
#: `backup_copy_dir` where every backup is copied (on Windows a UNC path
#: there is an SMB connection carrying the owner's sign-in, lansec-1025).
_THIS_COMPUTER_PREFERENCES: dict[str, object] = {
    "export_save_dir": None,
    "backup_copy_dir": None,
    "update_beta": False,
    "searxng_url": None,
    "update_channel": None,
    "show_console_on_startup": None,
    "close_to_tray": None,
    "new_window_on_launch": None,
    "desktop_companion": None,
    "searxng_autostart": False,
    "semantic_auto_install": False,
    "auto_update_enabled": False,
    "update_check_enabled": False,
    "web_search_enabled": False,
    "local_only_ai": True,
    "offline_lock": True,
    "session_idle_ttl_minutes": "shorter",
    "private_space_idle_minutes": "shorter",
    #: Both act on this computer (backup_bundle.KEPT_ON_RESTORE keeps them
    #: through a restore for the same reason): another device may turn them
    #: off, never on (L-general-449).
    "autonomous_tasks_enabled": False,
    "tools_enabled": False,
    #: An outside program changing notes, a browser-like fetch made from here,
    #: a model downloaded here, this computer's own hotkey, and a tool switched
    #: back on ("more": the switched-off list may only grow).
    "mcp_writes_enabled": False,
    "web_browser_reads": False,
    "voice_model": None,
    "quick_capture_hotkey": None,
    "quick_capture_hotkey_on": None,
    "disabled_tools": "more",
}


def _refused_elsewhere(request: Request | None, key: str, value: object, current: dict) -> bool:
    """Whether another device is asking to loosen a this-computer setting."""
    if request is None or not is_another_device(request):
        return False
    return _loosens(key, value, current)


def _loosens(key: str, value: object, current: dict) -> bool:
    """Whether this change would loosen a this-computer setting (any of them, for another device)."""
    if key not in _THIS_COMPUTER_PREFERENCES:
        return False
    before = current.get(key)
    if value == before:
        return False
    safe = _THIS_COMPUTER_PREFERENCES[key]
    if safe == "more":
        try:
            return not set(before or []) <= set(value or [])  # type: ignore[arg-type, call-overload]
        except TypeError:  # not a list of names, so nothing that keeps what is there
            return True
    if safe == "shorter":
        try:
            return int(value) > int(before or 720)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return True
    return safe is None or value != safe


def checked_restored_preferences(incoming: dict) -> tuple[dict, list[str]]:
    """A restored zip's settings, each one through what `PUT /preferences` does.

    A value that fails is dropped and the rest kept; only the key names come
    back, never the values (a skill's instructions are the owner's text). So is
    a key on no list, and one that loosens a privacy switch, as in a settings
    file (`_import_skip_reason`).
    """
    kept: dict = {}
    dropped: list[str] = []
    current = get_preferences()
    for key, value in incoming.items():
        try:
            if key in PreferencesBody.model_fields:
                PreferencesBody.model_validate({key: value})
                if _THIS_COMPUTER_PREFERENCES.get(key) is not None and _loosens(key, value, current):
                    raise ValueError("loosens a privacy setting")
            elif not backup_bundle.may_restore(key):
                raise ValueError("on neither list")
            kept[key] = _validated_preference(key, value)
        except (ValueError, HTTPException):
            dropped.append(str(key))
    return kept, dropped


@router.put("/preferences")
def update_preferences(
    body: PreferencesBody, request: Request, session: Session = Depends(get_session)
) -> dict:
    config = deps.get_config()
    current = get_preferences()
    if any(_refused_elsewhere(request, k, v, current) for k, v in body.model_dump(exclude_none=True).items()):
        raise HTTPException(status_code=403, detail=REFUSAL)
    #: An unset is a write of the default: it gets the same refusal, or a
    #: phone could loosen a this-computer setting by clearing it (L-general-449).
    unsetting = [k for k in (body.unset or []) if k in _THIS_COMPUTER_PREFERENCES]
    if unsetting:
        defaults = _preferences_from(_FreshConfig())
        if any(_refused_elsewhere(request, k, defaults.get(k), current) for k in unsetting):
            raise HTTPException(status_code=403, detail=REFUSAL)
    changed_keys = set()
    values = body.model_dump(exclude_none=True)
    for key in values.pop("unset", None) or []:
        if key in values:
            continue
        config.unset_preference(key)
        if key == "currency_rates":
            from tessellate.ai import currency_rates

            currency_rates.configure_rates(None)
        changed_keys.add(key)
    answered = values.pop("answered", None)
    if answered:
        config.set_preference(f"{answered}_choice_made", True)
    for key, value in _heard(config, values).items():
        _apply_preference(config, session, key, value)
        changed_keys.add(key)
    session.commit()
    _wake_autonomous(config, changed_keys)
    _apply_hotkey(config, changed_keys)
    opening.remember(config.data_dir, config.get_preference("ui_state", {}))  # written only when it differs
    return get_preferences()


def _apply_hotkey(config, changed_keys: set) -> None:  # noqa: ANN001
    if changed_keys & {"quick_capture_hotkey", "quick_capture_hotkey_on"}:
        hotkey.apply(
            config.get_preference("quick_capture_hotkey", hotkey.DEFAULT),
            bool(config.get_preference("quick_capture_hotkey_on", True)),
        )


@router.get("/hotkey/status")
def hotkey_status() -> dict:
    """Whether the global capture key is registered, and why not (core/hotkey.py)."""
    return hotkey.status().as_dict()


class PowerStateBody(BaseModel):
    on_battery: bool


@router.post("/power/state")
def power_state(body: PowerStateBody) -> dict:
    """The browser's battery reading (core/power.py): the server cannot read it itself."""
    from tessellate.core import power

    power.report(body.on_battery)
    return {"on_battery": power.on_battery()}


@router.get("/preferences/defaults")
def get_preference_defaults() -> dict:
    """What every preference is in a notebook that never set it (Settings' reset)."""
    return _preferences_from(_FreshConfig())


#: The file Settings, Import and export writes, so a file of something else
#: (a notebook export, a skill) is refused by name rather than half-read.
SETTINGS_FILE_KIND = "memorymap-settings"
SETTINGS_FILE_VERSION = 1

#: Preferences that describe this computer or this install's own bookkeeping,
#: not a choice a person would carry to another one: the detected time zone, a
#: folder path on this disk, and the one-time "seen it" flags.
_NOT_EXPORTED = frozenset(
    {"timezone", "week_start_locale", "briefing_last_slot", "season_locale", "export_save_dir", "backup_copy_dir", "console_view_intro_seen", "tray_hide_explained"}
)


#: Lists a settings file adds to rather than replaces (OPEN row 558): an
#: item with the same name is the file's, every other one stays. Undo sends
#: `replace_lists` so the list it puts back is the one that was there.
_MERGED_LISTS = {"skills": 30, "personas": 20, "style_sets": 20, "custom_templates": 20, "writing_guides": writing_guides.MAX_GUIDES}


def _merged_list(current: object, incoming: list, cap: int) -> list:
    names = {str(item.get("name") or "").strip().lower() for item in incoming if isinstance(item, dict)}
    kept = [
        item
        for item in (current if isinstance(current, list) else [])
        if isinstance(item, dict) and str(item.get("name") or "").strip().lower() not in names
    ]
    return [*incoming, *kept][:cap]


def _exportable_keys() -> list[str]:
    return [key for key in PreferencesBody.model_fields if key not in _NOT_EXPORTED]


@router.get("/preferences/export")
def export_preferences() -> dict:
    """Every setting a person chose, as one JSON document to keep or move."""
    current = get_preferences()
    return {
        "kind": SETTINGS_FILE_KIND,
        "version": SETTINGS_FILE_VERSION,
        "app_version": __version__,
        "exported_at": utcnow().isoformat(timespec="seconds"),
        "preferences": {key: current[key] for key in _exportable_keys() if key in current},
    }


def _settings_file_preferences(payload: dict) -> dict:
    """The `preferences` of a settings file, or the 422 saying why it is not one."""
    if payload.get("kind") != SETTINGS_FILE_KIND:
        raise HTTPException(status_code=422, detail="That file is not a Tessellate settings file.")
    version = payload.get("version")
    if not isinstance(version, int) or version > SETTINGS_FILE_VERSION:
        raise HTTPException(
            status_code=422,
            detail="That settings file is from a newer version of Tessellate; update this one first.",
        )
    incoming = payload.get("preferences")
    if not isinstance(incoming, dict):
        raise HTTPException(status_code=422, detail="That settings file holds no settings.")
    return incoming


def _import_skip_reason(request: Request, key: str, value, current: dict, exportable: set) -> str:
    """Why an imported key is left out, or "" when it may be applied."""
    if _refused_elsewhere(request, key, value, current):
        return "only the computer Tessellate runs on can change this"
    if key in _NOT_EXPORTED:
        return "belongs to the computer it came from"
    #: A file from anyone must not drop the Offline lock or open an outside connection (audit 2026-12-21, H3):
    #: the switches whose safe value is not "any change is refused" are set by hand in Settings, never by a file.
    if (key == "searxng_url" or _THIS_COMPUTER_PREFERENCES.get(key) is not None) and _loosens(key, value, current):
        return "loosens a privacy setting; change it in Settings, Privacy on this computer"
    if key not in exportable:
        return "not a setting this version has"
    try:
        PreferencesBody.model_validate({key: value})
    except ValueError:
        return "not a value this setting takes"
    return ""


@router.post("/preferences/import")
def import_preferences(payload: dict, request: Request, session: Session = Depends(get_session)) -> dict:
    """Apply a settings file, key by key, and say what was skipped and why.

    Each key is validated alone: one bad value (a file edited by hand, a key a
    newer version added) is reported and skipped rather than failing the whole
    file, so the rest still arrives. The writes go through `update_preferences`,
    so an imported value is cleaned exactly as one typed into Settings is.
    """
    incoming = _settings_file_preferences(payload)
    exportable = set(_exportable_keys())
    current = get_preferences()
    valid: dict[str, object] = {}
    skipped: list[dict[str, str]] = []
    unchanged = 0
    for key, value in list(incoming.items())[:400]:
        why = _import_skip_reason(request, key, value, current, exportable)
        if why:
            skipped.append({"key": key, "reason": why})
            continue
        if key in _MERGED_LISTS and isinstance(value, list) and not payload.get("replace_lists"):
            value = _merged_list(current.get(key), value, _MERGED_LISTS[key])
        if value is not None and current.get(key) != value:
            valid[key] = value
        else:
            unchanged += 1
    if valid:
        update_preferences(body=PreferencesBody.model_validate(valid), request=request, session=session)
    return {
        "applied": sorted(valid),
        "unchanged": unchanged,
        "skipped": skipped,
        "preferences": get_preferences(),
    }


@router.post("/system/console-mode", dependencies=[Depends(runs_on_this_computer)])
def set_console_mode(
    body: dict, background_tasks: BackgroundTasks, session: Session = Depends(get_session)
) -> dict:
    """Switch Dev view / User view *live*, not just for the next launch, 
    asked for directly: togglable from Settings as well as the tray. Saves
    the preference the same way PUT /preferences would, then (desktop app,
    Windows only) restarts the whole process into the new console mode via
    __main__.restart_in_console_mode.

    The restart itself runs as a FastAPI background task, which the ASGI
    server only invokes *after* this response has actually gone out, doing
    it inline would mean `os._exit(0)` races the response itself off the
    wire, and the frontend's toast would never show ("did it even work?").
    A relaunch this can't reach (not the desktop app, not Windows, no
    pythonw.exe next to this interpreter) still saves the preference; the
    caller just won't see it take effect until the next launch, same as any
    other preference.

    Only restarts when the value actually changes, the first-run intro
    prompt calls this unconditionally with whatever was picked, and picking
    the option that already matches the current mode (the default, most of
    the time) must not restart the app the user just opened.
    """
    show_console = bool(body.get("show_console_on_startup"))
    config = deps.get_config()
    already = bool(config.get_preference("show_console_on_startup", True))
    config.set_preference("show_console_on_startup", show_console)
    manager.log_action(
        session, "edited", "preferences", detail=f"show_console_on_startup={show_console}"
    )
    session.commit()

    restarting = False
    if (
        show_console != already
        and os.getenv("TESSELLATE_DESKTOP") == "1"
        and sys.platform == "win32"
    ):
        # The desktop entry point is the caller here, not a dependency: it
        # registers itself in `core/desktop_entry.py`.
        restart_in_console_mode = _desktop_entry().restart_in_console_mode

        restarting = True
        background_tasks.add_task(restart_in_console_mode, not show_console)
    return {"show_console_on_startup": show_console, "restarting": restarting}


def _desktop_entry():
    """The launcher module (`core/desktop_entry.py`): it registers itself, so
    this module never imports it."""
    return desktop_entry.current()


def _restart_or_stay() -> None:
    _desktop_entry().restart_app()
    #: Back here only when no new copy could be started: this one keeps the page's proof.
    launch_proof.take_carried()


@router.post("/system/restart", dependencies=[Depends(this_computer_only)])
def restart_app(background_tasks: BackgroundTasks, request: Request, response: Response) -> dict:
    """A plain restart, on request rather than tied to any one preference
    changing: ROADMAP item C, asked for directly. Several extras only take
    effect after a restart and the app said so without ever offering one;
    `restart_in_console_mode` already IS a generic "spawn a replacement
    process and exit this one," console-mode switching is just its first
    caller. This is the second: same mechanism, current console visibility
    preserved rather than flipped.

    `restart_app` in `__main__.py` starts a new copy that waits for this
    one to exit, then this one exits; the page waits for it and reloads.
    """
    #: Every launch the launcher made (INBOX 872: browser or desktop, any
    #: system, source or packaged), not only the desktop app on Windows. A bare
    #: `uvicorn --factory` or the tests have no launcher to start a new copy.
    if os.getenv("TESSELLATE_LAUNCHED") != "1" and os.getenv("TESSELLATE_DESKTOP") != "1":
        return {"restarting": False}
    if holds_proof(request):
        set_here_cookie(request, response, launch_proof.for_next_launch())
    background_tasks.add_task(_restart_or_stay)
    return {"restarting": True}


def _validated_skills(raw: list[dict]) -> list[dict]:
    """Every skill, normalised: or a 422 naming the one that's wrong."""
    from tessellate.ai import tools

    known = set(tools.TOOLS)
    shipped = {skill["name"] for skill in skills.builtins()}
    before = {s.get("name"): s for s in skills.stored(deps.get_config())}
    out = []
    for item in raw:
        try:
            skill = skills.normalise(item, known)
        except skills.SkillError as exc:
            raise HTTPException(
                status_code=422,
                # A `SkillError` is a sentence written for whoever wrote the
                # skill (ai/skills.py, held by tests/test_core_message_wording.py).
                detail=f"{exc} “{item.get('name', '?')}” was not saved.",
            ) from exc
        if skill["name"] in shipped:
            raise HTTPException(
                status_code=422,
                detail=f"“{skill['name']}” is a built-in skill. Pick another name.",
            )
        if origin := skills.saved_from(before.get(skill["name"]), skill):
            skill["origin"] = origin
        out.append(skill)
    return out


register_validator("skills", _validated_skills)
register_validator("writing_guides", writing_guides.validated)


def _small_class(config) -> bool:
    return skills.small_class(config)


@router.get("/skills")
def list_skills() -> dict:
    """Everything runnable: the shipped skills and the user's own.

    The built-ins used to be a list in `app.js`, which meant the server could
    not resolve a skill the user had just clicked, and every field added to a
    skill had to be added in two places. Served from here for the same reason
    the web-search providers are: the interface cannot then offer something
    the API would reject.
    """
    from tessellate.ai import tools

    from tessellate.ai import skill_folder
    from tessellate.api.routes_debug import shown_path

    config = deps.get_config()
    web_on = bool(config.get_preference("web_search_enabled", False))
    #: Phase E, decision 2: on a small model, a skill measured below the bar
    #: is labelled with why, rather than offered and hoped.
    rates = skills.measured_rates() if _small_class(config) else {}
    # "This one changes things" is a different question from "this one
    # uses tools", and the UI marks it as such. A skill with steps but no
    # declared tools could do anything, so it counts.
    catalog = [
        {
            **skill,
            "changes": bool(set(skill["tools"]) & tools.WRITE_TOOLS)
            or (not skill["tools"] and bool(skill["steps"])),
            "needs_larger_model": skills.larger_model_reason(skill["name"], rates) if rates else "",
            #: Runs with no model, composed from the notes (O7, `ai/skill_composer.py`).
            "composer": skill_composer.can_run(skill),
        }
        for skill in skills.catalog(config, set(tools.TOOLS))
        #: A shipped web skill is hidden while web search is off (L-chat-184);
        #: a user's own stays listed so it can still be edited.
        if not (skill.get("builtin") and skills.web_refusal(skill, web_on))
    ]
    where = skill_folder.folder(config)
    return {
        "skills": catalog,
        #: The user skills folder (B8): where to drop a `.md` skill, and every
        #: file there that did not load, with why, so a file that is not in
        #: the menu says so rather than being silently absent.
        "folder": {
            "path": shown_path(where) if where else "",
            "problems": skills.folder_skills(config, set(tools.TOOLS))[1],
        },
        "limits": {
            "skills": skills.MAX_SKILLS,
            "steps": skills.MAX_STEPS,
            "tools": skills.MAX_TOOLS,
            "inputs": skills.MAX_INPUTS,
        },
    }
