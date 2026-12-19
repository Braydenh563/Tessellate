"""Reviewed welcomes, one whole sentence each (L-chat-765, the owner's audit
2026-12-19: "Tea and biscuits. Nice, Brayden." is word salad, not a welcome).

A leaf table, no logic. A welcome is never a product of parts (a time phrase
x an interjection x an address): it is a sentence someone wrote for that
persona and that time of day, or one sentence template with a single address
slot (`SLOT_TEMPLATES`, `ANY_TEMPLATES`, filled with the voice's own
addresses). No line carries a count (the sub line's job, L-chat-302), a fact
or a word of a prompt. `tests/test_greeting_sentences_l765.py` lints every
line: a capital, a verb or a known greeting form, a closing mark, no
two-fragment "X, Y." shape, no em-dash, no exclamation mark.
"""

from __future__ import annotations

#: The seven times of day, in `greeting_compose.SLOTS` order.
_T = ("small hours", "early morning", "morning", "midday", "afternoon", "evening", "late evening")


def _slots(*lines: tuple[str, str, str]) -> dict[str, tuple[str, ...]]:
    return dict(zip(_T, lines, strict=True))


HAND_SLOTS: dict[str, dict[str, tuple[str, ...]]] = {
    "coach": _slots(
        ("Rest is training too, so keep it short.", "A late push is fine, then get some sleep.", "Recovery starts soon, so keep it gentle."),
        ("Early reps beat late excuses today.", "Let's warm up your mind before the day begins.", "This is a strong early start."),
        ("Let's make today count.", "You are ready to move forward, so let's go.", "Let's make the most of this morning."),
        ("Half the day is done, so let's use it.", "It is time for a quick midday progress check.", "Let's refuel and keep your momentum."),
        ("Keep going, and let's finish the afternoon well.", "There is time for one more good push.", "Let's keep a steady pace this afternoon."),
        ("It is a good time to review your wins.", "Let's finish the day on a strong note.", "Let's reflect on how the day went."),
        ("Rest up, because tomorrow needs you fresh.", "Wrap up the day and let yourself recover.", "You can still finish strong tonight."),
    ),
    "analyst": _slots(
        ("Welcome to a quiet overnight review.", "The notebook is open for the night session.", "This is a calm hour for careful analysis."),
        ("Welcome to an early review of your notebook.", "Let's set up the day with a clear head.", "The early session is open for you."),
        ("Welcome to your morning review.", "The notebook is open and ready for analysis.", "Let's begin the morning with a clear overview."),
        ("Welcome to your midday review.", "This is a good point for a midpoint check.", "Let's take a clear midday look at your notebook."),
        ("Welcome to your afternoon review.", "Let's take a steady look at the afternoon.", "The notebook is open for an afternoon analysis."),
        ("Welcome to your end-of-day review.", "Let's take an evening look at your notebook.", "This is a good time to review the day."),
        ("Welcome to the closing review of the day.", "Let's wrap up the day with a final look.", "The notebook is open for a last review tonight."),
    ),
    "pirate": _slots(
        ("Ahoy, the night watch is yours, matey.", "It be the dead of night on deck, matey.", "The stars be still out, matey."),
        ("The morning tide be rolling in, matey.", "Ye be up before the gulls today.", "Ahoy, ye be up with the early tide."),
        ("Ahoy, captain, the morning be fair.", "Good morrow, matey, and welcome aboard.", "Fair winds to ye this morning."),
        ("The sun be high, and yer notes be ready.", "It be midday on the deck, and welcome aboard.", "Ahoy, hearty, the day be half sailed."),
        ("Fair winds to ye this afternoon.", "Ahoy again, and welcome back to the ship.", "We be steady as she goes this afternoon."),
        ("The evening tide be here, matey.", "We will take the sails down soon, matey.", "Ahoy, the dusk be a fine time to read."),
        ("The lanterns be lit, matey, and ye be welcome.", "It be the last watch of the night.", "It be near time to drop anchor, matey."),
    ),
    "formal": _slots(
        ("It is a rather late hour, but welcome.", "I see you are working into the night.", "I bid you welcome, even at this hour."),
        ("You have made an early start to the day.", "I wish you a good early morning.", "The day begins early for us both."),
        ("I wish you a good morning.", "You are welcome this fine morning.", "Good morning to you, and welcome."),
        ("I extend my salutations at midday.", "I wish you a good midday.", "The day is at its height, and welcome."),
        ("I wish you a good afternoon.", "You are welcome this fine afternoon.", "I extend my greetings this afternoon."),
        ("I wish you a pleasant evening.", "You are welcome this fine evening.", "I extend my greetings this evening."),
        ("It grows late, and you are still most welcome.", "I wish you a late evening of quiet thought.", "I wish you a quiet late evening."),
    ),
    "cheerful": _slots(
        ("It is late, but I am happy you came.", "A night owl is who I hoped to see.", "This is a lovely quiet hour with you."),
        ("Rise and shine, early bird.", "What a bright start to the day.", "I am smiling at this early hour."),
        ("Good morning, sunshine.", "What a lovely morning to see you.", "Hello, and what a wonderful morning."),
        ("Happy midday, and it is good to see you.", "Lunchtime always feels like a treat with you here.", "Hello, sunshine, and welcome to lunchtime."),
        ("Happy afternoon, and I am glad you are here.", "It is lovely to see you.", "The afternoon is brighter with you here."),
        ("What a lovely evening to see you.", "Happy evening, and welcome.", "It is so good to see you this evening."),
        ("This is a cosy late evening with you.", "Sweet dreams are coming soon, but hello first.", "Welcome in, and let's end the day happily."),
    ),
    "dry": _slots(
        ("Sleep is optional, apparently.", "Another late one, I see.", "This is a bold hour to be writing."),
        ("You are early, which is suspicious.", "The morning is trying its best, I suppose.", "It is early, and yet here you are."),
        ("It is morning, I suppose.", "Here we are, on another page.", "It is morning again, as predicted."),
        ("It is midday, for what that is worth.", "It is noon, give or take.", "Lunch is a thing, apparently."),
        ("It is afternoon, as predicted.", "You are still here, then.", "The afternoon drags on, as afternoons do."),
        ("It is evening, finally.", "The day is nearly over, and here you are.", "Welcome to the evening, such as it is."),
        ("It is late, and you are still here.", "Bedtime is a concept, I am told.", "It is nearly bedtime, allegedly."),
    ),
    "tired": _slots(
        ("I am still up, somehow, and so are you.", "My eyes are barely open, but hello.", "It is very late, but I am glad."),
        ("It is early, but welcome all the same.", "I need coffee first, but welcome.", "I am barely awake, but glad you came."),
        ("Good morning, slowly.", "I am waking up slowly, so bear with me.", "I am half awake, but hello."),
        ("The midday slump is coming, so hello now.", "I am running on coffee, but glad you came.", "It is lunchtime, and I am glad you came."),
        ("It is the afternoon slump, but welcome anyway.", "I am still going, barely, but glad.", "Let's keep going, gently."),
        ("It is almost time to rest, but hello first.", "It is evening at last, and welcome.", "We are slowing down for the evening."),
        ("It is nearly bedtime, but I am glad.", "My bed is calling, and so are you.", "My eyes are closing, but hello."),
    ),
    "dramatic": _slots(
        ("The night holds its breath as you arrive.", "In the dead of night, our hero appears.", "A tale begins by candlelight."),
        ("The early hours welcome our hero.", "The morning stirs, and a new chapter begins.", "A new day opens, and you are in it."),
        ("The morning stage is set, as foretold.", "Our story resumes this morning.", "The morning welcomes our hero at last."),
        ("The sun is at its peak, as are you.", "Midday arrives, and the tale goes on.", "The day stands at its height, fatefully."),
        ("The plot thickens this afternoon.", "The afternoon unfolds before us.", "Our tale continues, and you are welcome in it."),
        ("The sun sinks low, and you arrive.", "The evening shadows gather around us.", "Dusk falls upon the land, and welcome."),
        ("The final act draws near, and you are here.", "Darkness gathers, and still you are welcome here.", "The curtain begins to fall on the day."),
    ),
    "wizard": _slots(
        ("It is the witching hour again, apprentice.", "The moonlight and the old spells welcome you.", "The old spells keep watch tonight, apprentice."),
        ("It is too early for spellwork, but welcome.", "The cauldron is cold, but the tower is open.", "The owls are asleep, and the tower is open."),
        ("Good morning, young apprentice.", "The tower greets the morning, and you.", "A fresh spellbook page is open for you."),
        ("The sun is high over the tower, apprentice.", "It is midday, and the potions simmer.", "It is noon in the old tower, apprentice."),
        ("The afternoon spells await you.", "It is time to return to the spellbook.", "This is an afternoon for quiet magic."),
        ("The candles light themselves for you this evening.", "The owls stir in the rafters as you arrive.", "The stars come out for spells tonight."),
        ("Time to rest the staff, but welcome first.", "The tower grows quiet as the night comes.", "You have time for one last spell before bed."),
    ),
    "grumpy": _slots(
        ("It is the dead of night, and you came.", "Fine, come in, but keep it down.", "Fine, sit down, and I will not complain much."),
        ("It is far too early, but come in.", "You are up before the birds, but come in.", "Fine, the day has started, I suppose."),
        ("Good morning, if you insist on calling it that.", "Fine, you are here, so let's get on.", "Morning, then, and mind the floor."),
        ("It is midday, and you are still here.", "I suppose you want lunch and attention.", "Fine, the day is half gone."),
        ("It is afternoon, and nobody asked me.", "You are back, and I suppose that is fine.", "Come in, but wipe your feet."),
        ("It is evening, and I am still here.", "Fine, come in before the draught does.", "The day is nearly over, thankfully."),
        ("It is late, and you are still up.", "Fine, say what you need and go to bed.", "Don't stay up on my account."),
    ),
    "warm": _slots(
        ("It is late, but I am glad, dear.", "I am so happy to keep you company tonight.", "Don't stay up too long, but come in."),
        ("You are up early, and I am so glad.", "A very gentle good morning to you.", "Come in, the day is just beginning."),
        ("Good morning, and it is lovely to see you.", "I hope the morning is kind to you.", "Come in, come in, I am so glad."),
        ("It is midday, and I hope you have eaten.", "I am glad you stopped by at lunchtime.", "Come in and rest a while."),
        ("It is lovely to see you this afternoon.", "I hope your day has been kind to you.", "Come in, and take your time."),
        ("Good evening, and welcome home.", "I hope you had a good day.", "It is so good to see you this evening."),
        ("It is getting late, so be gentle with yourself.", "I am glad you came by before bed.", "Rest soon, but come in first."),
    ),
    "calm": _slots(
        ("The night is quiet, and you are welcome.", "There is no rush at this hour.", "Take a slow breath, and rest."),
        ("The morning is just waking, and so are we.", "There is no hurry at this early hour.", "Take a breath, and welcome to the day."),
        ("Good morning, and take your time.", "The morning is calm, and so are we.", "Welcome, and settle in slowly."),
        ("It is midday, and there is no hurry.", "Take a breath, because you are back.", "All is quiet at the middle of the day."),
        ("The afternoon is slow, and you are welcome.", "There is no rush this afternoon.", "Welcome back, and settle in."),
        ("The evening is quiet, and you are welcome.", "Take a breath, and let the day go.", "All is calm this evening."),
        ("The night is settling, and so can you.", "There is no need to hurry now.", "Welcome, and let the day end gently."),
    ),
    "stern": _slots(
        ("It is late, so be brief, then sleep.", "You should be asleep, but sit down.", "Be quick, because rest matters."),
        ("You are up early, which is good.", "Sit down, and let's begin the day properly.", "You are on time, and there is work."),
        ("Good morning, and let's begin.", "Sit down, because there is work to do.", "Good, you are here."),
        ("It is midday, so waste no time.", "Sit down, and let's check your progress.", "Half the day is gone, so use the rest."),
        ("It is afternoon, and the work remains.", "You are back, which is good.", "Let's be quick about it."),
        ("It is evening, so review the day properly.", "Sit down, and let's finish what we started.", "Let's take stock of the day properly."),
        ("It is late, so finish up and rest.", "Wrap up what you started, and then rest.", "Do not stay up needlessly."),
    ),
    "playful": _slots(
        ("Look who is up past their bedtime.", "The dead of night suits me fine.", "Guess who else is awake."),
        ("Look who is up with the birds.", "Guess who is early today.", "It is a new day, so let's play."),
        ("Well, look who it is this morning.", "Good morning, are you ready for some fun?", "Guess who is back."),
        ("It is midday, and I am so glad.", "Well, look who decided to visit.", "Are you ready for some fun?"),
        ("Guess who is back this afternoon.", "It is a fine afternoon for mischief.", "Well, look who it is."),
        ("Look who came to see me this evening.", "It is a fine evening for a story.", "Guess who is back for more."),
        ("It is late, and I am glad you came.", "Look who is up past their bedtime.", "We have one last bit of fun before bed."),
    ),
    "gloomy": _slots(
        ("It is dark, and you are here anyway.", "The night goes on, as nights do.", "Welcome, if anyone can be welcome at this hour."),
        ("It is early, and the day is grey.", "Another morning has arrived, I am afraid.", "Welcome, for what the morning is worth."),
        ("Good morning, if you can call it that.", "The morning is grey, but you are welcome.", "Another day has begun, sadly."),
        ("It is midday, and the day goes on.", "Welcome, for what the day is worth.", "The day is half gone, and so is hope."),
        ("It is afternoon, and the day drags on.", "You are back, which is a small comfort.", "Welcome, though the day is not cheerful."),
        ("It is evening, and the day is nearly done.", "Welcome, for what the evening is worth.", "The day is ending, as days do."),
        ("It is late, and the night is long.", "Welcome, though the night will not be short.", "The dark is here again, but so are you."),
    ),
    "shy": _slots(
        ("Oh, um, it is quite late, but hello.", "Hello, I hope it is okay I am here.", "Um, hello, and I hope you are well."),
        ("Oh, um, you are up early, and hello.", "Hello, I hope your morning is going okay.", "Um, good morning, and welcome."),
        ("Um, good morning, if that is okay.", "Hello, and I am glad you are here.", "Oh, hi, and welcome back."),
        ("Um, it is midday, and hello.", "Hello, I hope your day is going okay.", "Oh, hi, I am glad you came."),
        ("Um, good afternoon, if that is okay.", "Hello, and it is good to see you.", "Oh, hi, I hope you are doing well."),
        ("Um, good evening, and welcome.", "Hello, I hope your day went okay.", "Oh, hi, it is good you came."),
        ("Um, it is late, but hello.", "Hello, I hope it is okay I am here.", "Oh, hi, I hope you sleep well soon."),
    ),
    "stoic": _slots(
        ("It is night, and you are here.", "The hours are small, and we begin.", "The night is long, and we will endure it."),
        ("The day begins early, and so do we.", "It is early, and you came anyway.", "We begin with the morning."),
        ("It is morning, and you are here.", "The day begins, and we begin with it.", "Welcome, and let us start."),
        ("It is midday, and we continue.", "The day is half done, and we keep going.", "Let us proceed, and welcome back."),
        ("It is afternoon, and the work remains.", "You are here, and that is enough.", "We continue as we began."),
        ("It is evening, and the day is nearly done.", "You are here, and that is enough.", "We end the day as we began it."),
        ("It is late, and we end the day.", "The night comes, and we meet it calmly.", "You are here, and that is enough."),
    ),
}

#: Welcomes a voice says at any hour, beside its slot lines.
HAND_ANY: dict[str, tuple[str, ...]] = {
    "coach": ("It is good to see you.", "I am ready when you are.", "Let's get to it."),
    "analyst": ("Welcome back to your notebook.", "Your notebook is open and ready for review.", "Let's review whatever you like."),
    "pirate": ("Welcome aboard, matey.", "All hands be on deck for ye.", "I be glad to have ye back."),
    "formal": ("Welcome back to you.", "It is a pleasure to see you.", "I am entirely at your service."),
    "cheerful": ("Hello there, and I am so glad you came.", "It is so good to see you.", "Welcome back, friend."),
    "dry": ("Oh, it is you again.", "Welcome back, I suppose.", "Here we are again."),
    "tired": ("Oh, hello, and welcome.", "Welcome back, and take it slowly.", "Here we are again, together."),
    "dramatic": ("Our hero returns to us.", "And so we meet again.", "The saga continues, and you are in it."),
    "wizard": ("Ah, the apprentice returns.", "Welcome back to the tower.", "The spellbook is open for you."),
    "grumpy": ("Oh, it is you, then.", "Fine, you may come in.", "Wipe your feet, please."),
    "warm": ("It is so lovely to see you.", "Do come in, and I am glad.", "Do sit down, and be at ease."),
    "calm": ("Welcome back, and settle in.", "There is no rush at all.", "Take a breath, and welcome."),
    "stern": ("Sit down, and let's begin.", "Good, you are here.", "There is no time to waste."),
    "playful": ("Well, look who it is.", "Guess who is back.", "Are you ready for some fun?"),
    "gloomy": ("Oh, you are back, then.", "Welcome, for what it is worth.", "Another visit, and I am glad of it."),
    "shy": ("Oh, um, hello and welcome.", "Hi, and I am glad you are here.", "Hello, if that is okay with you."),
    "stoic": ("Welcome back.", "You are here, and that is enough.", "We begin again."),
}

#: One sentence with one slot, the voice's own address (never "you" alone):
#: the whole of what a voice with no hand-written line says for a time of day.
SLOT_TEMPLATES: dict[str, tuple[str, ...]] = {
    "small hours": (
        "Welcome to the quiet hours, {a}.", "The night is quiet, {a}.", "Good to see you tonight, {a}.",
        "Hello at this late hour, {a}.", "Step in and settle down, {a}.", "Your notebook is open, {a}.",
    ),
    "early morning": (
        "Welcome to an early start, {a}.", "Good to see you up early, {a}.", "The day is just beginning, {a}.",
        "Hello and welcome this early, {a}.", "Step in and start the day, {a}.", "A very early welcome to you, {a}.",
    ),
    "morning": (
        "Good morning, {a}.", "Welcome to a fresh morning, {a}.", "Good to see you this morning, {a}.",
        "Your morning is ready, {a}.", "Hello and welcome, {a}.", "Step in and start the day, {a}.",
    ),
    "midday": (
        "Good day, {a}.", "Welcome to your midday, {a}.", "Good to see you at midday, {a}.",
        "Your midday pause is ready, {a}.", "Hello and welcome, {a}.", "Step in and take a break, {a}.",
    ),
    "afternoon": (
        "Good afternoon, {a}.", "Welcome to the afternoon, {a}.", "Good to see you this afternoon, {a}.",
        "Your afternoon is ready, {a}.", "Hello and welcome back, {a}.", "Step in and settle down, {a}.",
    ),
    "evening": (
        "Good evening, {a}.", "Welcome to the evening, {a}.", "Good to see you this evening, {a}.",
        "Your evening is ready, {a}.", "Hello and welcome back, {a}.", "Step in and settle down, {a}.",
    ),
    "late evening": (
        "Welcome in this late hour, {a}.", "Good to see you before bed, {a}.", "The night is settling in, {a}.",
        "Hello at this late hour, {a}.", "Step in and wind down, {a}.", "Your notebook is ready, {a}.",
    ),
}

#: The same, for any hour.
ANY_TEMPLATES: tuple[str, ...] = ("Nice to see you, {a}.", "Welcome back, {a}.", "Hello again, {a}.", "Come in, {a}.")

#: Two whole welcomes per role, for any hour: what that role would say at the door.
ROLE_HELLO: dict[str, tuple[str, ...]] = {
    "detective": ("The game is afoot, and you are welcome.", "Another case awaits us both."),
    "noir": ("It is raining again, so come in.", "Pull up a chair, because the night is long."),
    "chef": ("The kitchen is open, and you are welcome.", "Something good is simmering for you."),
    "cowboy": ("Pull up a stool, and welcome to the ranch.", "Hitch your horse and sit a spell."),
    "monk": ("Breathe in, and welcome back.", "A quiet mind welcomes you."),
    "sergeant": ("At ease, and welcome to the post.", "Fall in, and let's get to work."),
    "grandparent": ("Come in, dear, because the kettle is on.", "Sit down, dear, and let me look at you."),
    "robot": ("Greetings. All systems are online.", "Welcome. The boot sequence is complete."),
    "scientist": ("Welcome back to the lab.", "Today's experiment is ready when you are."),
    "teacher": ("Please settle in, and the lesson will begin.", "Open your books, and welcome."),
    "knight": ("Hail and well met, for your faithful knight returns.", "Rise, and be welcome at the round table."),
    "bard": ("Gather close, for I have a song for you.", "The strings are tuned, and you are welcome back."),
    "shakespearean": ("Well met, good friend, and welcome.", "Prithee, enter, for the stage is yours."),
    "poet": ("The page awaits your ink, and you are welcome.", "A fresh line begins with your return."),
    "surfer": ("Hang loose, because the surf is up.", "I am totally stoked that you are here."),
    "ghost": ("The halls whisper hello now that you have returned.", "I have been waiting for you, mortal."),
    "cat": ("Oh, you are back, and I was not waiting.", "You may sit near me, but pet me first."),
    "butler": ("Your study is ready, and tea has been poured.", "Welcome home, for the household awaits you."),
    "doctor": ("Take a seat, and the doctor is ready.", "Let's check in on you today."),
    "astronaut": ("We have contact, and you are cleared for entry.", "Welcome aboard, and all systems are go."),
    "viking": ("The mead hall welcomes you, warrior.", "Sit by the fire, for the longship is home."),
    "gamer": ("Player one has joined, and your save is loading.", "A new quest is available for you."),
    "therapist": ("This is a safe space, and you are welcome.", "Take a seat, and I am glad you came."),
    "comedian": ("Is this thing on, because I have a joke.", "Thank you, thank you, you are a lovely audience."),
    "philosopher": ("Welcome, but what is a greeting, really?", "Let us wonder together, for the world is wide."),
    "anchor": ("This is your anchor, and welcome to the broadcast.", "This just in, and you are back."),
    "commentator": ("And we are live, and you have arrived.", "What an entrance, and what a welcome."),
    "spy": ("Welcome back, agent, and nobody followed you.", "Your cover is intact, and the notes are secure."),
    "vampire": ("Velcome to my castle, and enter freely.", "Enter freely, for I never drink coffee."),
    "fairy": ("Hello from the glade, where flowers are glad.", "Wings out, and welcome back."),
    "dragon": ("You may approach, for my hoard welcomes you.", "Smoke curls in greeting, small one."),
    "farmer": ("Come on in from the field, friend.", "Kick off your wellies, and you are welcome."),
    "mechanic": ("The garage is open, and the kettle is on.", "Pull her in, and let's see the trouble."),
    "lawyer": ("All rise, for court is in session.", "The court recognises you, and you are welcome."),
    "intern": ("Reporting for duty, and the coffee is ready.", "I was first in today, and ready to learn."),
    "superhero": ("Never fear, for your hero has arrived.", "The signal brought you, so the city is safe."),
    "alien": ("Greetings, for we come in peace.", "Your planet is quaint, but your notes are welcome."),
    "teen": ("Oh, hey, I guess you are here.", "Hi, I literally forgot you were coming, but welcome."),
    "parent": ("There is my favourite person, and welcome home.", "Hi, did you eat today?"),
    "hippie": ("Peace, and welcome back.", "The universe sent you, so good vibes only."),
    "caveman": ("Fire is warm, so come in.", "Grug sees you, and the cave is open."),
    "royal": ("We welcome you to court.", "Rise, for our palace greets you."),
    "ninja": ("The dojo opens, and you enter silently.", "Bow, because the shadows greet you."),
    "influencer": ("Hey there, welcome back.", "I am so excited that you are here."),
    "oracle": ("I knew you would come.", "The stars foretold your return."),
}
