"""How long and in what tone answers are, said in chat (L-chat-801): the phrase table for the held directives.

`chat_directives` holds a style for the chat (or for good, in What it remembers) once it is told one. Its reader
took "use short answers" and "be more formal" and missed the rest of the class: the comparatives ("shorter",
"more detailed", "less wordy"), the tones ("friendlier", "plain", "no jokes") and the way back ("normal length").
This module is that table, one row per style, read by `chat_directives` with its own cue and shape rules.
"""

from __future__ import annotations

#: (key, label, the acknowledgement, the saved preference's words, the model's instruction, the styles it replaces)
SPECS: tuple[tuple[str, str, str, str, str, str], ...] = (
    ("detailed", "detailed answers", "I'll give fuller answers", "Give detailed answers.", "give a fuller answer, with a supporting detail for each point", "brief normal"),
    ("normal", "normal length answers", "I'll go back to answers of a normal length", "Use normal length answers.", "answer at a normal length, a short paragraph or two", "brief detailed"),
    ("plain", "plain language", "I'll keep to plain words", "Use plain language.", "use plain, everyday words and short sentences, no jargon", ""),
    ("friendly", "a friendly tone", "I'll keep a friendly tone", "Use a friendly tone.", "use a warm, friendly, casual tone", "formal"),
    ("serious", "no jokes", "I'll skip the jokes", "No jokes.", "no jokes or playful asides", "playful"),
    ("playful", "a playful tone", "I'll keep it playful", "Be playful.", "be light and playful, with the odd joke", "serious"),
)

#: "Make your answers shorter": the rule said about the answers themselves (L-general-3080).
_YOURS = r"\b(?:make|keep) (?:your |the )?(?:answers|replies|responses) (?:a bit |a little |much |more )?"
FORMAL_MORE = "|" + _YOURS + r"formal\b"

#: What each style's own words are (matched on the folded lower-case text).
TARGETS: dict[str, str] = {
    "detailed": (
        r"\b(?:be|get|go|make it|keep it|answer|reply|respond|write) (?:more |much more |a bit more |very )?(?:detailed|thorough|verbose|in[- ]depth|comprehensive)\b"
        r"|\bmore detail(?:ed)? (?:answers|replies|responses)\b|\b(?:detailed|longer|fuller|thorough|in[- ]depth) (?:answers|replies|responses)\b"
        r"|\b(?:make )?(?:your )?(?:answers|replies|responses) (?:longer|detailed|fuller|more detailed|a bit longer)\b|\bmore detail please\b|\b(?:give|show) me more detail(?:ed)? (?:answers|replies)\b"
    ),
    "normal": (
        r"\bnormal (?:length|size)\b|\b(?:normal|default|regular|standard) (?:length )?(?:answers|replies|responses)\b"
        r"|\b(?:answer|reply|respond|write) (?:at )?(?:a )?normal length\b|\blength (?:back )?to (?:normal|default)\b|\bdefault length\b"
    ),
    "plain": (
        r"\b(?:talk|speak|write|answer|reply|explain|say it|say things|be) (?:more )?(?:plainly|simply|in plain (?:english|words|language|terms)|in simple (?:words|terms|language))\b"
        r"|\bplain (?:english|language|words|terms)\b|\bsimple (?:words|language|terms)\b|\bno jargon\b|\bless jargon\b|\b(?:plainer|simpler) (?:answers|replies|words|language)\b"
        + "|" + _YOURS + r"(?:plain|plainer|simple|simpler)\b"
    ),
    "friendly": (
        r"\b(?:be|sound|stay|talk|speak|write|answer|reply|keep it) (?:more |a bit |a little |very )?(?:friendly|friendlier|warm|warmer|casual|casually|relaxed|chatty|informal(?:ly)?)\b"
        r"|\b(?:friendly|friendlier|casual|informal|warm|relaxed) (?:tone|voice|style|answers|replies)\b|\bmore (?:friendly|casual|informal)\b"
        + "|" + _YOURS + r"(?:friendly|friendlier|warm|warmer|casual|informal)\b"
    ),
    "serious": (
        r"\bno (?:more )?(?:jokes|joking|puns|humou?r|banter)\b|\b(?:stop|quit|skip|drop) (?:the |all )?(?:jokes|joking|humou?r|puns|banter)\b|\b(?:be|sound) (?:more |very )?serious\b"
        + "|" + _YOURS + r"(?:serious)\b"
    ),
    "playful": r"\b(?:be|get|sound|stay) (?:more |a bit |a little |very )?(?:playful|funny|silly|jokey|witty|fun)\b|\bmore (?:playful|jokes)\b" + "|" + _YOURS + r"(?:playful|funny|funnier|fun)\b",
}
#: The comparatives of "brief", added to its own reader.
BRIEF_MORE = (
    "|" + _YOURS + r"(?:shorter|briefer|brief|short|concise)\b"
    r"|\b(?:answer|reply|respond|write|talk|speak|go) (?:a bit |a little |much )?(?:shorter|briefer|more briefly|in fewer words)\b|\bshorter (?:answers|replies|responses)\b"
    r"|\b(?:stop|quit) being (?:so |too )?(?:wordy|verbose|long)\b|\btoo (?:long|wordy|verbose)\b|\bless (?:wordy|verbose)\b|\bto the point\b"
)
#: Said as a complaint or a plain state, with no verb to tell (the cue `chat_directives` wants).
TOLD = (
    r"^(?:(?:that'?s|this is|it'?s|your (?:answers|replies) are|answers are|replies are)\s+)?too (?:long|wordy|verbose)\b"
    r"|^(?:no|no more|stop the|stop|skip the|quit the|enough|cut the|cut out the)\s+(?:jokes|joking|puns|humou?r|banter)\b"
    r"|^(?:normal|default) (?:length|answers|replies|responses)\b|^(?:more detail(?:ed)? please|more detail)$"
    r"|^(?:(?:give|show) me |i (?:want|need|prefer|would like) |i'?d (?:like|prefer) )?(?:shorter|briefer|longer|fuller|more detailed|detailed|plainer|simpler|friendlier|more formal|short|brief) (?:answers|replies|responses)\b"
    r"|^(?:stop|quit) being\b"
)
NAMES: dict[str, str] = {
    "detailed": r"\bdetail\w*|\bthorough|\blong(?:er)? answers|\bverbose",
    "normal": r"\bnormal length|\bdefault length",
    "plain": r"\bplain\w*|\bsimple|\bjargon",
    "friendly": r"\bfriend\w*|\bcasual|\binformal|\bwarm",
    "serious": r"\bjok\w*|\bhumou?r|\bpuns?\b|\bserious",
    "playful": r"\bplayful|\bfunny|\bsilly|\bwitty",
}
