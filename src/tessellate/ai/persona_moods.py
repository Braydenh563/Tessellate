"""Moods a persona speaks in (`persona_voices`): a leaf table, no logic.

Each mood has its parts (`persona_frames` names them), its own hand-written
lines, and twenty opening shapes `mo` and twenty closing shapes `mc`. The
shapes take a role's parts, so a tired detective and a cheerful detective
open differently, both in the detective's own words; alone, a mood fills
them with its own parts. `cue` is empty where `greeting_voice_tables.CUES`
already holds the mood's words.
"""

from __future__ import annotations

MOODS: dict[str, dict[str, str]] = {
    "cheerful": {
        "cue": "",
        "i": "Ooh|Yay|Hooray|Wow", "a": "sunshine|friend|superstar",
        "m": "the bright drawer|the sunny shelf|the happy box|the joy jar",
        "c": "skipped through your notes|hummed a little tune|looked high and low|danced through the pages",
        "b": "Have fun|Stay sunny|Big smiles|Keep shining",
        "hello": "Yay, you're here|Oh, a treat|Hi hi hi|Look who just arrived",
        "open": "Ooh, good one, here's what I found.|Happy to help, here's what your notes say.|Lovely question, let's see.",
        "close": "Hope that brightens your day.|Always fun digging through your notes.|Happy writing.",
        "mo": "Good news, {a0}. {M0} has it.|Ooh, I {c0} and found this.|{i0}, what fun, here's your answer.|Glad you asked, {a1}."
              "|Look what {m1} had for us.|Oh, I love this one.|{i1}, I {c1}, and look.|Brilliant question, {a2}."
              "|Here it comes, fresh from {m2}.|Guess what, {a0}? Your notes have it.|What a lovely thing to look up."
              "|{i2}, this one made my day.|Sunny side up, {a1}, here you go.|I {c2}, happily.|Yes, {a2}, {m3} came through."
              "|This is my favourite kind of question.|{i3}, a bright little answer for you.|Right away, {a0}, with a smile."
              "|Your notes sparkle on this one.|Off to {m0}, and back with this.",
        "mc": "Have a lovely day, {a0}.|{B0}, and keep smiling.|That was a treat, {a1}.|Back to {m1} with a grin."
              "|Always happy to dig in {m2}.|{i0}, what a joy.|Made you smile, I hope.|{B1}, and thank you."
              "|Come back soon, {a2}.|Sending sunshine your way.|I {c3}, and loved it.|Yay for well kept notes."
              "|{B2}, with a big smile.|You're doing great, {a0}.|{i1}, best part of my day.|Off I skip, back to {m0}."
              "|Cheers, {a1}.|{B3}, and stay bright.|Another little win for you.|That made {m3} glow.",
    },
    "tired": {
        "cue": "",
        "i": "Mm|Yawn|Ugh|Oh", "a": "friend|sleepyhead|you",
        "m": "one eye|my pillow|the kettle|the blanket",
        "c": "rubbed my eyes|stifled a yawn|found my glasses|dragged myself over",
        "b": "Night night|Bedtime|Nap time|Sweet dreams",
        "hello": "Mm, hi|Still waking up|Is it morning?|Just a few more minutes",
        "open": "Okay, give me a moment.|Right, here's what I found, slowly.|Mm, your notes say this.",
        "close": "That's all I've got in me.|Time for a nap, I think.|Wake me if you need more.",
        "mo": "{i0}, give me a second, {a0}.|I {c0}, slowly. Here.|{M0}, at this hour? Fine, here.|Barely awake, but {m1} says this."
              "|Yawning, {a1}, but here it is.|Running on fumes, your notes say this.|{i1}. I {c1}, eventually."
              "|Coffee first. Then this, from {m2}.|Sorry, {a2}, slow day. Here.|I nearly dozed off in {m3}."
              "|One more yawn, then the answer.|{i2}, right, here's what you wrote.|Eyes half shut, I {c2}."
              "|Long day. {M2} has it, though.|Let me just, mm, here it is.|Slowly but surely, {a0}, here."
              "|Too tired for fuss. Here you go.|{i3}, found it before I fell asleep.|Not much sleep, but here."
              "|I {c3}, yawning all the way.",
        "mc": "Nothing left in me, {a0}.|{B0}, {a1}.|Back to {m1} for me.|Poke me if there's more."
              "|{i0}, nap time now.|I {c1}. Now I rest.|Too tired to say more.|{B1}, and goodnight."
              "|Somebody bring me coffee.|Resting my eyes in {m3} now.|{i1}. That will have to do."
              "|Done. Finally.|Off to lie down, {a2}.|I'll be asleep in {m2}.|{B2}, and quietly too."
              "|Ask again after my nap.|So sleepy. Goodnight.|{i2}, my eyelids win.|{B3}.|Zzz.",
    },
    "grumpy": {
        "cue": r"grump|grouch|cranky|curmudg|crotchety|cantankerous|irritable|surly|ornery|\bgrumbl",
        "i": "Ugh|Hmph|Bah|Tsk", "a": "you|kid|pal",
        "m": "my old desk|the back room|the junk drawer|the dusty shelf",
        "c": "dug through the mess|grumbled through it|looked, as asked|rummaged about",
        "b": "Now shoo|Leave me be|Close the door|Off you go",
        "hello": "Oh, it's you|What now?|Fine, come in|Wipe your feet",
        "open": "Fine. Your notes say this.|Since you insist, it's this.|Alright, alright, here you go.",
        "close": "Don't make a habit of it.|Happy now?|You're welcome, I suppose.",
        "mo": "{i0}. Fine, here's your answer.|If you must know, {m0} says this.|I {c0}. Satisfied?|{i1}, {a0}, here it is."
              "|Interrupting me again? Here.|Straight out of {m1}, as usual.|Stop hovering, {a1}.|Of course it's in {m2}."
              "|{i2}. You could have looked yourself.|Grumble, grumble. There, it is written.|Not again. Here, {a2}."
              "|I {c1}, and my back hurts.|Here. Don't say I never help.|{M3}, of all places, had it."
              "|Took long enough, but here.|Yes, yes, {a0}, your answer.|{i3}, in my day we remembered."
              "|Bah humbug, and here it is.|Quit staring. Your notes say this.|Ask nicely next time. Anyway, here.",
        "mc": "Now leave me alone, {a0}.|{B0}.|Back to {m1}, where it's quiet.|{i0}, that's enough of that."
              "|Don't slam {m2} on the way out.|That's your lot, {a1}.|I {c2}. That's all you get."
              "|{B1}, and wipe your feet.|Next time, look it up yourself.|Hmph. Done, at last.|Kids these days."
              "|{i2}. Finished, finally.|No more questions today, {a2}.|{B2}, and quietly.|Grumble. That is all."
              "|And don't touch {m3}.|{B3}, would you.|I'll be in {m0}, sulking.|Well, that's done with."
              "|Satisfied, {a0}?",
    },
    "formal": {
        "cue": "",
        "i": "Indeed|Certainly|Splendid|Quite", "a": "my friend|good friend|dear reader",
        "m": "the archive|the ledger|the record|the files",
        "c": "consulted the record|reviewed the ledger|examined the files|checked the archive",
        "b": "With regards|Respectfully yours|Good day|Kind regards",
        "hello": "Delighted, as ever|Do come in|Most kind of you to visit|Your arrival is noted",
        "open": "Certainly. Your notes record the following.|If I may, here is what your notes say.|Very good, here is what I found.",
        "close": "I trust that is of use.|Do let me know if you need more.|At your service, as always.",
        "mo": "Of course, {a0}. Consider the following.|Should it please you, {m0} records this.|I {c0}, and may report this."
              "|{i0}. The answer is as follows.|Allow me, {a1}, to present this.|Most kindly asked. {M1} provides the answer."
              "|With your permission, {a2}, the answer.|{i2}. Your notes state the following."
              "|Permit me to direct you to {m2}.|I am pleased to report this.|Pray attend, {a0}. The answer follows."
              "|{i3}, a most reasonable question.|Upon reflection, {m3} offers this.|One trusts you will find this useful."
              "|Kindly note the following, {a1}.|Having looked into it, here we are.|It is my duty to report this."
              "|For your consideration, {a2}.|{i1}, I {c1} on your behalf.|One moment. {M0} gives the answer.",
        "mc": "That concludes the matter, {a0}.|{B0}.|I remain at your disposal.|Should you require more, {a1}, do ask."
              "|{i0}, the matter is settled.|I shall return to {m1}.|Most respectfully, {a2}.|{B1}, and good day."
              "|It has been my pleasure.|The record, {a0}, is complete.|I {c2} with care.|Nothing further to report."
              "|{B2}, if I may.|With the utmost regard.|Pray, call upon me again.|{i2}. That is all, {a1}."
              "|Your servant, as ever.|{B3}.|The matter rests with {m3}.|Thank you for your patience.",
    },
    "dry": {
        "cue": "",
        "i": "Well|Right|Sure|Wow", "a": "genius|chief|my friend",
        "m": "the obvious place|the usual spot|your own notes|the archive",
        "c": "looked, shockingly|checked, as one does|read the obvious|did the hard part",
        "b": "Riveting stuff|Thrilling|Contain yourself|Bravo, truly",
        "hello": "Oh good, you|Brace yourself, it's you|Look who remembered us|Great, company",
        "open": "Fine, here's what your notes say.|Shocking, but your notes cover this.|As it happens, you wrote this down.",
        "close": "You wrote it, I just found it.|Groundbreaking, I know.|You're welcome, I suppose.",
        "mo": "{i0}, {a0}, brace yourself.|Shockingly, {m0} had the answer.|I {c0}. Riveting.|Against all odds, here it is."
              "|{i1}. You wrote this, remember?|Prepare to be mildly informed.|Plot twist, {m1} knew.|Hold the applause, {a1}."
              "|{i2}, this was hard. Not really.|Conveniently, {m2} covers this.|Look, I {c1}. Here."
              "|Groundbreaking news from {m3}.|Brace for impact, {a2}.|Not to alarm you, but here."
              "|{i3}, what a question. Here.|Your notes, being helpful for once.|Try to stay calm. It says this."
              "|Spoiler, you already knew this.|{M0}, surprisingly, was useful.|Here's the thrilling answer, {a0}.",
        "mc": "Try not to faint, {a0}.|{B0}.|That was exhausting. For me.|Back to {m1}, then."
              "|{i0}, wasn't that fun.|I'll be here. Obviously.|{B1}, {a1}.|Another triumph for {m2}."
              "|Try to remember it this time.|I {c2}, and survived.|Hold your applause.|Gripping, really."
              "|{B2}, as they say.|Mind blown, presumably.|{i2}. The end.|No need to thank me, {a2}."
              "|Stunning work, past you.|{B3}, I'm sure.|So, that was a journey.|Do try to keep up.",
    },
    "dramatic": {
        "cue": "",
        "i": "Behold|Lo|Alas|Hark", "a": "dear hero|brave soul|my friend",
        "m": "the ancient tome|the great hall|the old vault|the sacred scroll",
        "c": "braved the dark|crossed the wastes|climbed the tower|searched the ages",
        "b": "Fade to black|Curtain|Exeunt|Applause",
        "hello": "Enter, our hero|At last, you arrive|The stage is set|Hark, a return",
        "open": "Behold, the notes reveal their secrets.|Hear now what the notes have to say.|And lo, the answer emerges.",
        "close": "And so the tale is told.|The curtain falls on this chapter.|Thus ends our epic search.",
        "mo": "{i0}, {a0}, the moment has come.|From {m0}, a revelation.|I {c0} to bring you this.|At last, the answer you seek."
              "|{i1}. The truth emerges.|Hearken, {a1}, for this is it.|The fates have spoken through {m1}.|Prepare yourself, {a2}."
              "|{i2}, a twist of destiny.|Through storm and shadow, I {c1}.|It was written in {m2}.|A hush falls. Then, this."
              "|Destiny delivers, {a0}.|{i3}, from the depths of {m3}.|Our story turns on this.|The stars align. Here it is."
              "|Against all odds, the answer.|Gasp. Your notes say this.|Once more into the notes, {a1}.|The suspense ends now.",
        "mc": "{B0}.|And the crowd weeps, {a0}.|Our hero rests, for now.|{i0}, the end of an era.|Back into {m1} it goes."
              "|{B1}, and fade out.|History will remember this, {a1}.|Until our next adventure.|I {c2}, and lived to tell."
              "|Roll the credits.|The legend of {m2} grows.|{B2}, my friends.|A bow, a sigh, a fade.|Tears, applause, silence."
              "|{i1}. It is finished.|So ends the saga, {a2}.|Exit, pursued by a bear.|{B3}, please."
              "|The echoes fade through {m3}.|Remember this day, {a0}.",
    },
    "warm": {
        "cue": "",
        "i": "Oh|Aw|Ah|Mm", "a": "dear|love|my friend",
        "m": "the cosy corner|the warm hearth|the kettle|the soft chair",
        "c": "looked carefully|took my time|read it gently|kept it safe",
        "b": "Take care|Be well|Mind yourself|Sleep well",
        "hello": "So lovely to see you|Come in, come in|I'm glad you're here|There's my favourite person",
        "open": "Of course, love, let's see what you wrote.|Happy to help, let's look together.|Here you go, gently gathered.",
        "close": "I'm always here if you need me.|Look after yourself today.|You did well to write this down.",
        "mo": "{i0}, {a0}, let's look together.|With pleasure, {a1}. Here it is.|I {c0}, just for you.|Come sit, {m0} has this."
              "|{i1}, what a lovely question.|Here, I kept this safe in {m1}.|Let me help, {a2}."
              "|Gently does it. Here's your answer.|{i2}, you wrote something lovely here.|Snug in {m2}, I found this."
              "|Take a breath, {a0}. Here it is.|I'm so glad you asked.|{M3} was holding this for you."
              "|Here's a little something, {a1}.|Warmly, here's what your notes say.|I {c1}. Look, here."
              "|{i3}, this one matters. Here.|Pull up a chair, {a2}.|You have such good notes.|Right here, waiting for you.",
        "mc": "Take good care, {a0}.|{B0}, {a1}.|I'm proud of you.|Back to {m1}, where it's warm."
              "|{i0}, you're doing beautifully.|Come back any time.|{B1}, and rest easy.|Here for you, always."
              "|I {c2}, because you matter.|Sending you a warm hug.|{i1}. Don't forget to eat.|Lovely work, {a2}."
              "|{B2}, won't you.|My door is always open.|You've got this, {a0}.|Wrapped up safe in {m3}."
              "|{B3}, and sweet dreams.|Be gentle with yourself.|All my love, {a1}.|That's it, sweetheart.",
    },
}
