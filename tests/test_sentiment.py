"""Source text: two tests read the vendored file and its licence as text, because what they keep (its imports, its MIT
notice) is the file's words, not behaviour. The VADER fallback (L-chat-394): about 70 labelled sentences per task.

Measured in the app, with the 300-word tables alone and with VADER behind them
(threshold 0.4, fixed in advance): persona tone 49/69 to 66/69, a person's mood
49/72 to 67/72, intent routing 45/79 to 66/79. The tests below turn VADER off
and require it to win by a margin, so the gain is checked, not remembered.
The labels are the author's, so a different reader would move the numbers a
little; the floors sit below what was measured. VADER reads only a sentence
shaped like a remark (`sentiment.remark_band`, L-world-class-930, 931): with
the yes/no questions and bare subjects added, mood 55/78 to 74/78 and routing
60/91 to 82/91.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tessellate.ai import composer_compose as cc
from tessellate.ai import intent, sentiment
from tessellate.ai import persona_voices as pv

ROOT = Path(__file__).resolve().parents[1]

TONE = [
("a warm and caring nurse", "pos"), ("a gentle grandmother who loves to help", "pos"), ("a cheerful and kind librarian", "pos"),
("a supportive coach who believes in me", "pos"), ("a friendly neighbour, always happy to chat", "pos"), ("a sweet, loving assistant", "pos"),
("an enthusiastic and delightful tour guide", "pos"), ("a radiant, optimistic life coach", "pos"), ("someone generous, encouraging and wonderful", "pos"),
("a joyful companion who celebrates every win", "pos"), ("a compassionate listener", "pos"), ("a bubbly, excited best friend", "pos"),
("a pleasant, upbeat barista who makes your day", "pos"), ("a good-natured mentor who is proud of you", "pos"), ("a brilliant, charming host who adores guests", "pos"),
("a lovely old gardener, patient and gracious", "pos"), ("a funny, delightful storyteller", "pos"), ("a hopeful and inspiring teacher", "pos"),
("a thoughtful friend who is always glad to help", "pos"), ("a smiling, welcoming concierge", "pos"), ("an affectionate puppy of an assistant", "pos"),
("a kindhearted fairy godmother", "pos"), ("a wholesome, cosy innkeeper", "pos"), ("a cheery sailor full of good humour", "pos"),
("a stern drill sergeant", "neg"), ("a harsh, unforgiving critic", "neg"), ("a gloomy, pessimistic poet", "neg"),
("a cold and brutal interrogator", "neg"), ("a grumpy old wizard who hates being disturbed", "neg"), ("a ruthless, demanding boss", "neg"),
("a bitter, cynical detective", "neg"), ("a rude and impatient waiter", "neg"), ("a melancholy ghost who is sad and lonely", "neg"),
("a furious, angry warlord", "neg"), ("a dreary, depressed robot", "neg"), ("a mean, nasty bully", "neg"),
("a strict headmaster, severe and unsmiling", "neg"), ("a hostile, sarcastic grouch", "neg"), ("an anxious, miserable pessimist", "neg"),
("a creepy, sinister butler", "neg"), ("a bleak, doom-laden prophet", "neg"), ("a terrible-tempered chef who screams", "neg"),
("an irritable, bad-tempered sailor", "neg"), ("a disappointed, bitter schoolmaster", "neg"), ("a vengeful, dark assassin", "neg"),
("a tough, merciless trainer", "neg"), ("a hateful, spiteful rival", "neg"), ("a lazy, sullen teenager", "neg"),
("a precise archivist", "neu"), ("a pirate captain", "neu"), ("a medieval scribe", "neu"),
("an accountant who answers in short sentences", "neu"), ("a robot from the year 3000", "neu"), ("a museum curator", "neu"),
("a Victorian detective", "neu"), ("a spreadsheet expert", "neu"), ("a Scottish fisherman", "neu"),
("a technical writer", "neu"), ("a space station engineer", "neu"), ("a weather forecaster", "neu"),
("a lawyer who speaks formally", "neu"), ("a taxi driver from Dublin", "neu"), ("a historian of the Roman empire", "neu"),
("a calm monk", "neu"), ("a quiet, patient archivist", "neu"), ("an old cowboy", "neu"),
("a librarian who whispers", "neu"), ("a minimalist who keeps answers brief", "neu"), ("a cartographer", "neu"),
]

MOOD = [
("This is great, thank you so much!", "pos"), ("I love how this turned out", "pos"), ("What a wonderful surprise today", "pos"),
("I'm so happy with the new flat", "pos"), ("Brilliant, that worked perfectly", "pos"), ("Feeling really good about the interview", "pos"),
("We had an amazing weekend at the lake", "pos"), ("I'm excited to start the course tomorrow", "pos"), ("That was a lovely dinner, what did I cook?", "pos"),
("Best holiday ever, show me the photos notes", "pos"), ("I am proud of finishing the marathon", "pos"), ("Such a fun afternoon with the kids", "pos"),
("Delighted that the offer came through", "pos"), ("Today was really enjoyable", "pos"), ("Thrilled with how the garden is growing", "pos"),
("Great news, I got the job", "pos"), ("I appreciate the help with my notes", "pos"), ("The concert was fantastic, remind me who played", "pos"),
("Super pleased with my progress this month", "pos"), ("Lucky me, I found the old recipe", "pos"), ("Congrats to us, the launch went well", "pos"),
("Honestly the best coffee I have had", "pos"), ("Cheers, that was really helpful", "pos"), ("Smiling because the test results were good", "pos"),
("I'm so stressed about the exam tomorrow", "neg"), ("I'm completely overwhelmed with work", "neg"), ("This is useless, it never works", "neg"),
("I hate when the app loses my notes", "neg"), ("I'm worried I forgot the deadline", "neg"), ("Ugh, this is so frustrating", "neg"),
("I feel terrible about missing the meeting", "neg"), ("I'm really sad that Mum is ill", "neg"), ("This day has been awful", "neg"),
("I am furious that they cancelled my flight", "neg"), ("I'm scared the results will be bad", "neg"), ("Everything is going wrong lately", "neg"),
("I'm exhausted and miserable", "neg"), ("I'm disappointed in how I handled the argument", "neg"), ("It was a horrible, painful week", "neg"),
("I'm so lonely since the move", "neg"), ("I can't cope with all these bills", "neg"), ("Nothing I write is any good, I give up", "neg"),
("I feel guilty about forgetting her birthday", "neg"), ("My head hurts and I'm anxious about tomorrow", "neg"), ("They were rude and I'm still angry", "neg"),
("The worst meeting of my life, I'm devastated", "neg"), ("I'm afraid I have lost the contract", "neg"), ("Annoyed that the train was late again", "neg"),
("What did I write about the boiler?", "neu"), ("Show me my notes on Spanish verbs", "neu"), ("When is my dentist appointment?", "neu"),
("List the tags I used in March", "neu"), ("Summarise last week", "neu"), ("How many notes mention the budget?", "neu"),
("What's the wifi password I saved?", "neu"), ("Find the note about the bike service", "neu"), ("Give me the recipe for lentil soup", "neu"),
("Which books did I finish this year?", "neu"), ("Open the project plan", "neu"), ("quick, what time is the meeting", "neu"),
("tldr of my notes on taxes", "neu"), ("Where did I put the car insurance details?", "neu"), ("What did I plan for Tuesday?", "neu"),
("Count my entries from June", "neu"), ("Tell me about the trip to Lisbon", "neu"), ("Who did I meet at the conference?", "neu"),
("Show the list of films I want to watch", "neu"), ("What is on my reading list?", "neu"), ("Pull up the notes tagged garden", "neu"),
("Remind me what the landlord said", "neu"), ("Briefly, what are my goals for May?", "neu"), ("Read me the shopping list", "neu"),
#: A notes question names no mood of the person's, however its subject reads (L-world-class-931).
("when is the cancer screening", "neu"), ("the killer whale documentary", "neu"), ("notes on death valley trip", "neu"),
("the dead battery receipt", "neu"), ("the attack plan for the chess club", "neu"), ("did Ana like the gift", "neu"),
]

ROUTE = [
("I'm so tired of this rain", "smalltalk"), ("Ugh, what a terrible morning", "smalltalk"), ("I love this weather today", "smalltalk"),
("I feel really sad right now", "smalltalk"), ("This is the best day ever", "smalltalk"), ("I'm so stressed out lately", "smalltalk"),
("Wow, that is amazing", "smalltalk"), ("I hate Mondays", "smalltalk"), ("Feeling great about everything today", "smalltalk"),
("I'm fed up with everything", "smalltalk"), ("Today was awful", "smalltalk"), ("I'm so happy right now", "smalltalk"),
("That made me so angry", "smalltalk"), ("I'm really proud of myself today", "smalltalk"), ("Life is wonderful", "smalltalk"),
("I'm feeling lonely tonight", "smalltalk"), ("What a lovely evening", "smalltalk"), ("I can't stand this heat", "smalltalk"),
("I'm so excited for the weekend", "smalltalk"), ("Everything feels hopeless", "smalltalk"), ("I'm worried about tomorrow", "smalltalk"),
("This traffic is horrible", "smalltalk"), ("I feel so much better today", "smalltalk"), ("Today sucks", "smalltalk"),
("I'm absolutely thrilled", "smalltalk"), ("I'm devastated", "smalltalk"), ("You are brilliant", "smalltalk"),
("This is so frustrating", "smalltalk"), ("I'm bored out of my mind", "smalltalk"), ("Love you, you are the best", "smalltalk"),
("I'm exhausted and miserable", "smalltalk"), ("Such a beautiful sunset tonight", "smalltalk"), ("I had a terrible night's sleep", "smalltalk"),
("I'm in such a good mood", "smalltalk"), ("It's been a horrible week", "smalltalk"), ("Feeling anxious again", "smalltalk"),
("Things are looking up", "smalltalk"), ("My cat is adorable", "smalltalk"), ("I'm so grateful for today", "smalltalk"),
("What did I write about the boiler", "notes"), ("Show me my notes on Spanish verbs", "notes"), ("When is my dentist appointment", "notes"),
("What was my worst day last month", "notes"), ("Find the notes where I was angry", "notes"), ("Which meetings made me happy this year", "notes"),
("Summarise the notes I wrote about my stressful week", "notes"), ("What did I say about the terrible hotel", "notes"),
("Where did I save the wifi password", "notes"), ("List my happiest memories", "notes"), ("What are my notes on the new boss", "notes"),
("Tell me about the trip to Lisbon", "notes"), ("Who did I meet at the conference", "notes"), ("What did the landlord say about the deposit", "notes"),
("How much did the holiday cost", "notes"), ("What do I think about the job offer", "notes"), ("Why was I upset after the call with Sam", "notes"),
("What were the good things about last year", "notes"), ("Pasta recipes I loved", "notes"), ("The recipe I hated", "notes"),
("Which books did I enjoy most", "notes"), ("What worried me in March", "notes"), ("Everything about the garden project", "notes"),
("My plans for the weekend", "notes"), ("Reasons I was frustrated at work", "notes"), ("The great idea I had about the app", "notes"),
("What did I write when I felt sad", "notes"), ("Notes on the awful commute", "notes"), ("Remember the lovely cafe in Paris", "notes"),
("Birthday ideas for Mum", "notes"), ("What happened at the wedding", "notes"), ("The argument with my brother", "notes"),
("How did the interview go", "notes"), ("What is the best way I found to study", "notes"), ("What did I decide about the car", "notes"),
("What are the problems with the kitchen", "notes"), ("Things I am afraid of", "notes"), ("Show my favourite quotes", "notes"),
("Summarise the terrible meeting", "notes"), ("What did the doctor say about my pain", "notes"),
#: A question with its "?" left off and a bare subject are searched, however VADER scores their words (L-world-class-930):
#: a misread question is never searched, which costs more than a remark read as a question.
("did I love the Piranesi book", "notes"), ("was the plumber good", "notes"), ("did Sam help with the garden", "notes"),
("can you help me with my essay", "notes"), ("did I enjoy the ramen", "notes"), ("did the surgery go well", "notes"),
("quokka festival", "notes"), ("my birthday party", "notes"), ("the party at Ana's", "notes"),
("good restaurants in Lisbon", "notes"), ("the worst flight I took", "notes"), ("Sam's wedding", "notes"),
]

#: persona_voices.tone names a mood: warm, cheerful and playful lean positive, stern and gloomy negative.
_LEAN = {"warm": "pos", "cheerful": "pos", "playful": "pos", "stern": "neg", "gloomy": "neg"}
_EMOTION = {"upbeat": "pos", "stressed": "neg", "upset": "neg"}


def _score(cases, fn) -> float:  # noqa: ANN001
    return sum(fn(text) == label for text, label in cases) / len(cases)


def test_each_task_has_at_least_sixty_labelled_sentences() -> None:
    assert min(len(TONE), len(MOOD), len(ROUTE)) >= 60


def test_persona_tone_reads_the_lean_of_a_prompt() -> None:
    def lean(text: str) -> str:
        names = pv.tone(text.lower()) or pv.lean_tone(text)
        return _LEAN.get(names[0], "neu") if names else "neu"

    assert _score(TONE, lean) >= 0.92


def test_a_persons_mood_is_read_from_their_words() -> None:
    assert _score(MOOD, lambda t: _EMOTION.get(cc.read_emotion(t), "neu")) >= 0.9


def test_a_remark_is_talked_back_to_and_a_request_is_searched() -> None:
    assert _score(ROUTE, intent.classify) >= 0.82


def test_vader_beats_the_tables_alone_on_every_task(monkeypatch) -> None:  # noqa: ANN001
    def lean(text: str) -> str:
        names = pv.tone(text.lower()) or pv.lean_tone(text)
        return _LEAN.get(names[0], "neu") if names else "neu"

    def scores() -> tuple[float, float, float]:
        return (_score(TONE, lean), _score(MOOD, lambda t: _EMOTION.get(cc.read_emotion(t), "neu")), _score(ROUTE, intent.classify))

    with_vader = scores()
    monkeypatch.setattr(sentiment, "band", lambda text: "neu")
    tables_only = scores()
    assert all(w - t >= 0.15 for w, t in zip(with_vader, tables_only, strict=True)), (with_vader, tables_only)


def test_the_tables_keep_the_last_word_where_they_know_the_words() -> None:
    assert cc.read_emotion("I'm so stressed about the exam tomorrow") == "stressed"
    assert cc.read_emotion("quick, what time is the meeting") == "rushed"
    assert pv.tone("a stern drill sergeant")[:1] == ("stern",)


def test_scores_stay_in_range_and_empty_text_is_neutral() -> None:
    assert sentiment.compound("") == 0.0
    assert sentiment.band("   ") == "neu"
    assert sentiment.band("this is wonderful, thank you") == "pos"
    assert sentiment.band("this is awful, I hate it") == "neg"
    assert -1.0 <= sentiment.compound("not good, not bad!!!") <= 1.0


def test_the_vendored_module_can_not_reach_the_network() -> None:
    tree = ast.parse((ROOT / "src" / "tessellate" / "vendor" / "vaderSentiment.py").read_text(encoding="utf-8"))
    modules = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    modules |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not modules & {"requests", "urllib", "http", "socket", "httpx", "httpx2", "aiohttp", "ftplib", "smtplib"}
    assert (ROOT / "src" / "tessellate" / "vendor" / "vaderSentiment.LICENSE.txt").read_text(encoding="utf-8").startswith("The MIT License")
