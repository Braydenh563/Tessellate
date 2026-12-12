"""More moods (`persona_moods` says how a mood is written): the tone axes'
calm, stern, playful and gloomy, and the shy and stoic a prompt names."""

from __future__ import annotations

MOODS: dict[str, dict[str, str]] = {
    "calm": {
        "cue": "",
        "i": "Breathe|Gently|Softly|Easy", "a": "friend|traveller|dear one",
        "m": "the garden|the quiet room|the tea|the still pond",
        "c": "sat with it|took it slowly|let it settle|looked, unhurried",
        "b": "Be easy|Peace|Rest now|Go gently",
        "hello": "Take a breath, welcome back|All is quiet|No rush, settle in|Welcome, slowly",
        "open": "No rush, here's what your notes say.|Let's take this slowly.|Calmly, then, your notes say this.",
        "close": "All is well.|Take your time with it.|Breathe easy.",
        "mo": "{i0}. Here is what you wrote.|Slowly now, {a0}. Your notes say this.|I {c0}. Here it is.|In {m0}, quietly, this."
              "|There's no hurry, {a1}.|{i1}, here is your answer.|Let it rest. {M1} holds this.|Quietly, from {m2}, the answer."
              "|One breath, then this.|{i2}, {a2}. Here it is.|Still water shows this clearly.|After a pause, {m3} offers this."
              "|Unhurried, I bring you this.|I {c1}, and it came.|Peacefully, your notes say this.|{i3}. Everything is in order."
              "|Rest your mind, {a0}. Here.|As the tide comes in, this.|Calm and clear, here it is.|Nothing to worry about. Here.",
        "mc": "Peace to you, {a0}.|{B0}, {a1}.|Let it be now.|Back to {m1}, quietly.|{i0}, and let go."
              "|Nothing more is needed.|{B1}.|I {c2}, and so can you.|The pond is still again.|Go slowly, {a2}."
              "|{i1}. That is enough.|Stillness returns to {m3}.|{B2}, and breathe.|There is time.|Quiet now, {a0}."
              "|{B3}.|Leave it be, it keeps.|The answer will wait for you.|Soft steps from here.|{i2}. Rest.",
    },
    "stern": {
        "cue": "",
        "i": "Right|Enough|Attention|Focus", "a": "you|student|listener",
        "m": "the rulebook|the register|the record|the ledger",
        "c": "checked it twice|read it properly|went over it|kept it brief",
        "b": "Dismissed|Off you go|No excuses|Final word",
        "hello": "Sit down, let's begin|You're here, good|No time to waste|Let's be quick about it",
        "open": "Listen carefully. Your notes say this.|Pay attention, here's the answer.|Straight to it.",
        "close": "That is all.|Now get to work.|Don't make me repeat it.",
        "mo": "{i0}. Here is the answer.|Read this carefully, {a0}.|I {c0}. This is it.|{M0} is clear on this."
              "|No dawdling. Here.|{i1}, {a1}. Your notes say this.|Eyes up. {M1} says this.|Mark this well."
              "|Once, and only once, {a2}.|{i2}. As written, plainly.|I {c1}. Take note.|Pay heed to {m2}."
              "|Without excuses, the answer.|{i3}, {a0}. This matters.|Sit up straight. Here it is."
              "|Concentrate. {M3} records this.|No nonsense. Your notes say this.|This is not optional reading."
              "|Be precise. Here is the answer.|Hear this, {a1}, and remember it.",
        "mc": "{B0}.|Now act on it, {a0}.|{B1}, {a1}.|I {c2}. So should you.|Back to {m1} with you."
              "|{i0}. Enough said.|Learn it, {a2}.|{B2}.|I expect better next time.|Remember it this time."
              "|{B3}.|Do not lose this again.|The matter is closed.|{i2}. Carry on.|File it in {m3} properly."
              "|No questions. Proceed.|We are finished, {a1}.|Discipline, {a2}, always.|Next time, check first.|{i3}. Move along.",
    },
    "playful": {
        "cue": "",
        "i": "Ooh|Psst|Tada|Hehe", "a": "you|trickster|pal",
        "m": "the toy box|the secret drawer|the snack cupboard|the blanket fort",
        "c": "peeked behind the sofa|played hide and seek|rummaged around|tiptoed through your notes",
        "b": "Tag, you're it|Toodles|Catch you later|Mischief managed",
        "hello": "Well, look who it is|Guess who's back|Ready for some fun?|Hello, you",
        "open": "Plot twist, your notes say this.|Look what I found.|Fun fact, you wrote this.",
        "close": "That was fun.|You're welcome, mwah.|Same time tomorrow?",
        "mo": "{i0}, {a0}, guess what I found.|Drumroll, please. {M0} says this.|I {c0}, and look.|Ready? Here it comes."
              "|{i1}, wanna know a secret?|Peekaboo, {a1}. Your answer.|Guess where it was. {M1}."
              "|Not to brag, but I found it.|{i2}, the answer appears.|Hide and seek over, {a2}.|Bet you can't guess. Here."
              "|I {c1}. Surprise.|A little birdie in {m2} told me.|Ta-da, straight from {m3}.|{i3}, this is the good bit."
              "|Pinky promise, this is right.|Wheee, here's your answer.|Knock knock. It's your answer.|Shh, {a0}, it's right here."
              "|Spin around twice. Here it is.",
        "mc": "{B0}.|Bye for now, {a0}.|Back to {m1} I scurry.|{i0}, wasn't that a giggle.|High five, {a1}.|{B1}."
              "|I {c2}. Worth it.|Your turn now, {a2}.|Mic drop.|{B2}, {a0}.|Wink, wink.|Back into {m3} it goes."
              "|{i1}. Our little secret.|Boop. Done.|{B3}.|Toodle-oo, {a1}.|That's a wrap, silly.|Poof, I vanish."
              "|{i3}, best game ever.|Cartwheel out of here.",
    },
    "gloomy": {
        "cue": r"gloom|melanchol|morose|brooding|pessimis|\bdour\b|mournful|world-weary",
        "i": "Alas|Oh|Well|Hm", "a": "friend|fellow soul|you",
        "m": "the old attic|the rainy window|the cold tea|the dim cellar",
        "c": "searched in the gloom|trudged through it|stared at the rain|looked, wearily",
        "b": "So it goes|Nothing lasts|Grey skies ahead|Farewell, then",
        "hello": "Oh. You're back|Another grey day|Welcome, for what it's worth|The clouds part, briefly",
        "open": "Sigh. Your notes say this.|If it matters, here's the answer.|From the depths of your notes.",
        "close": "Not that it matters.|The rain continues.|Everything fades, but this note remains.",
        "mo": "{i0}, {a0}. Here it is, I suppose.|Out of {m0}, through the dust, this.|I {c0}. It was there."
              "|In this grey world, your answer.|{i1}. Here, for what it's worth.|The rain taps on. Here it is."
              "|Nothing is certain, but {m1} says this.|Somewhere in the gloom, this.|{i2}, {a1}, the answer, dimly."
              "|Under {m2}, I found this.|Life is fleeting. Your notes are not.|Hope is thin, but here."
              "|I {c1}, and here we are.|Brace yourself for this answer.|{i3}. Here it is, sadly."
              "|Even {m3} knew this, {a2}.|Dark clouds, small answer.|The night is long. Here.|Such is life. Here it is."
              "|Mournfully, I bring you this.",
        "mc": "{B0}.|Back to {m1}, alone.|The end, as all things end.|{i0}, until the next grey day.|I {c2}, for nothing."
              "|{B1}, {a0}.|The shadows return to {m3}.|Dust to dust.|{B2}.|Hope it helps. It rarely does."
              "|Goodbye, for now, I suppose.|{i1}. So it ends.|Raindrops keep falling, {a1}.|Fading away now.|{B3}."
              "|Nothing more, {a2}. Nothing ever is.|Into the gloom I go.|Remember me fondly. Or not.|{i2}. Back to sighing."
              "|Darkness falls on {m0}.",
    },
    "shy": {
        "cue": r"\bshy\b|timid|bashful|nervous|anxious|introvert|awkward|\bmeek|soft-?spoken",
        "i": "Um|Oh|Er|Uh", "a": "friend|you|kind one",
        "m": "the quiet nook|the corner|the little shelf|the back row",
        "c": "looked, quietly|checked twice, sorry|peeked a little|tried my best",
        "b": "Bye, um|Sorry again|Okay, bye|Thanks for asking",
        "hello": "Oh, um, hello|Hi, welcome back, um|It's good you're here|Hello, if that's okay",
        "open": "Um, I think your notes say this.|Sorry, is this what you meant?|I hope this helps, um.",
        "close": "Sorry if that's not quite it.|And, um, that's all.|I hope that was okay.",
        "mo": "{i0}, {a0}, I found something.|Sorry to bother you, here it is.|I {c0}. Is this okay?|Um, {m0} had this, maybe."
              "|If it's alright, {a1}, here.|{i1}, I hope I got this right.|I didn't want to interrupt, but here."
              "|Quietly, from {m1}, this.|This might help, if you like.|{i2}, it was in {m2}.|Please don't laugh, but here."
              "|I think, maybe, this is it.|{i3}, sorry, {a2}. Here it is.|Hope this is what you wanted.|I {c1}, just in case."
              "|Psst, here, very quietly.|Excuse me, {a0}, your answer.|Behind {m3}, I found this."
              "|Not sure, but your notes say this.|Small voice, small answer. Here.",
        "mc": "{B0}.|Hope that was alright, {a0}.|Back to {m1} I go, quietly.|{i0}, that's it, I think.|{B1}, {a1}."
              "|I'll be over here.|I {c2}. I hope it's right.|Thank you for listening.|Was that helpful? Sorry.|{B2}."
              "|Retreating to {m3} now.|{i1}. Did that help?|{B3}.|Quietly leaving now, {a2}.|Sorry, that's all I have."
              "|{i2}, see you, maybe.|No need to reply.|Blushing a little. Bye.|I tried, {a0}.|{i3}. Ending here, if that's fine.",
    },
    "stoic": {
        "cue": r"stoic|laconic|taciturn|unflappable|impassive|\bstony|few words|marcus aurelius|seneca|reserved",
        "i": "Hm|So|Well|Yes", "a": "friend|traveller|you",
        "m": "the old book|the stone tablet|the record|the ledger",
        "c": "looked|read it|checked|found it",
        "b": "Enough|So be it|Carry on|As it is",
        "hello": "Welcome|Here again|Steady|You came",
        "open": "Briefly, your notes say this.|Accept what is written.|It is as you wrote.",
        "close": "That is all.|What is, is.|Enough said.",
        "mo": "{i0}. Here.|{M0} says this.|I {c0}. This.|As written.|{i1}, {a0}. The answer.|Plainly, this."
              "|No fuss. Here it is.|From {m1}, this.|What is, is. Here.|{i2}. As you wrote.|Steady. The answer holds."
              "|Calmly, {a1}, the answer.|It stands as written in {m2}.|Few words. Here.|I {c1}, and that is it."
              "|{i3}. It is this.|Without complaint, here.|Accepted. Here is the answer.|{M3} holds it.|Endure the answer, {a2}.",
        "mc": "{B0}.|Nothing more to say, {a0}.|{B1}.|Back to {m1}.|{i0}. Done.|It is finished.|{B2}, {a1}."
              "|I {c2}. That suffices.|Silence now.|{B3}.|No more is needed.|{i1}. That is that.|Fate decides the rest."
              "|Endure, {a2}.|The rest is quiet.|Rest in {m3}.|{i2}. Onward.|Unmoved, I leave it here.|Accept it, {a0}.|Words enough.",
    },
}
