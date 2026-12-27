"""The question inside a message told with its background is answered as the same question asked alone (L-chat-8402).

Before, 66 of these 80 answers differed from the bare question's: "I have been feeling tired lately and my doctor said to
cut down on screens, how much did the plumber quote" was met with "That sounds like a draining day".
"""

from __future__ import annotations

import re

import pytest

from tessellate.ai.composer_ask_apart import asked_of

NOTES = (
    "Sleep log\nNo coffee after 2pm and phone out of the bedroom. Slept 7 hours three nights running.",
    "Sourdough starter\nFeed it 50 g flour and 50 g water every morning.",
    "Ring the plumber\nMarek quoted £180 for the leaking tap.",
    "Trip to Lisbon\nFlight is on 14 March at 9:40, hotel is Casa do Sol.",
    "Gym plan\nSquats and rows on Mondays, run on Thursdays.",
    "Car\nMOT is due on 3 February. The garage is Hendersons.",
)
ASKS = (
    "what did I write about sleep",
    "when is my flight to Lisbon",
    "how much did the plumber quote",
    "what is the capital of Peru",
    "how do I feed my sourdough starter",
    "show me my gym plan",
    "who won the 1966 world cup",
    "what's 15% of 80",
    "how many notes do I have",
    "which garage do I use",
)
TOLD = (
    "I have been feeling tired lately and my doctor said to cut down on screens, {}",
    "so my sister is coming over later and the house is a mess. {}?",
    "{}? I'm trying to get organised before the weekend",
    "Long day at work today, my boss moved the meeting again and I missed lunch. Anyway, {}?",
    "hey, been meaning to sort this for ages, {}",
    "My friend asked me earlier and I couldn't remember: {}?",
    "{}, my wife keeps asking me",
    "I was talking to Tom about it and he didn't believe me. {}",
)
#: Messages of other shapes, each with the ask in it.
SHAPES = (
    ("I'm sat in the waiting room bored. tell me a joke", "tell me a joke"),
    ("I think I'm getting old, how many days until Christmas", "how many days until Christmas"),
    ("What does ephemeral mean? Saw it in a book", "What does ephemeral mean?"),
    ("The garden looks great now. when did I plant the tomatoes, was it april?", "when did I plant the tomatoes, was it april?"),
    ("I love my cat. what do cats eat", "what do cats eat"),
    ("OMG today was mental. Anyway what was the name of the plumber", "what was the name of the plumber"),
    ("Do you know what, I've had enough. what's in my calendar next week", "what's in my calendar next week"),
    ("The kids keep fighting, how do I get red wine out of a carpet", "how do I get red wine out of a carpet"),
    ("I'm at the shop, what did I put on my shopping list?", "what did I put on my shopping list?"),
    ("My head hurts, what's paracetamol", "what's paracetamol"),
    ("Not sure if you can help but how many ounces are in a pound", "how many ounces are in a pound"),
    ("Sorry to bother you, I know it's late, but when does the clinic open", "when does the clinic open"),
    ("Thanks for that, really useful. What about my car insurance?", "What about my car insurance?"),
    ("I went to see the flat in Leith, which was lovely, and I need to decide soon. what did I write about the Leith flat", "what did I write about the Leith flat"),
    ("we've been told the school is shut on friday, is there anything on my list for friday?", "is there anything on my list for friday?"),
    ("Tom, who is a doctor, told me to walk more. how many steps is a mile", "how many steps is a mile"),
    ("when was the last time I went swimming? I feel so unfit", "when was the last time I went swimming?"),
    ("I ran 5k this morning! how many km is a marathon", "how many km is a marathon"),
    ("work was awful today. what did I do last week?", "what did I do last week?"),
    ("right so I was at the pub with Dave and he reckons Everest is in India, where is Everest", "where is Everest"),
    ("We were arguing about this at dinner. How tall is the Eiffel Tower?", "How tall is the Eiffel Tower?"),
)
#: The background is part of what is asked, or there is no question in it: left as typed.
WHOLE = (
    "can you also remind me to buy the pitbull tickets at 930?? they come out at 10pm",
    "which note is longer, running log or baking",
    "what is closer to town, looking glass cafe or the feeling well",
    "If I have 3 apples and give 1 away, how many are left?",
    "24 sweets, 6 friends, how many each",
    "On Monday, what have I got on?",
    "Lisbon, Tokyo or Porto, which is the cheapest",
    "what is the capital of Peru, Lima or Cusco?",
    "ive got 5 exams and havent started. help me make a timetable, i can do 6 hours a day",
    "I've fallen out with my friend, what should I do?",
    "My back hurts, what exercises can I do?",
    "I'm vegetarian, what can I cook tonight?",
    "My sister Bea is coming over, when is her birthday?",
    "My laptop won't turn on, how do I fix it?",
    "the dentist moved to 4pm tomorrow. when is it?",
    "A train leaves at 9 and does 60 mph, how far does it go in 2 hours",
    "when is the history essay due and how many words",
    "who won in 1966, england or west germany?",
    "translate this into french: i am late, where is my bag",
    "what's wrong with this sentence, me and him went to the shop",
    "I had a horrible day",
    "my dentist appointment is on Friday at 3",
    "what did I write about sleep",
    "summarise my notes on the flat, they are a mess",
    "I paid £40 for the table and sold it for £65, how much did I make",
    "can you remind me to ring mum, I keep forgetting",
    "what do my notes say about Tom, the one from work",
    "when i got home the door was open, what do I do",
    "I have £200 and rent is £150, how much is left",
    "who is Marek, the plumber?",
    "if it rains on Saturday, what are my plans?",
    "I like jazz, recommend me an album",
    "my boss is annoying. write him an email",
    "Bea likes climbing and Tom likes chess. who likes climbing?",
    "is a tomato a fruit",
    "how do I tell my boss I'm leaving, I am scared of him",
    "what is the best phone, i have 300 quid",
    "remind me to ring mum at 5, what's on tomorrow",
    "add milk to my list, have I got eggs on there?",
    "I've got a meeting at 3 and it takes 40 minutes to get there, what time do I leave",
    "There are 12 boys and 15 girls. How many children are there in the class",
    "The boiler service, what date did I book",
    "The Lisbon trip, when is it",
    "my chest feels tight and my left arm is numb, what is the capital of Peru",
    "My head hurts",
)


@pytest.mark.parametrize("told", TOLD)
def test_the_ask_is_cut_from_what_is_told_around_it(told):
    assert [asked_of(told.format(ask)).rstrip("?") for ask in ASKS] == list(ASKS)


@pytest.mark.parametrize("message, ask", SHAPES)
def test_the_ask_is_found_in_messages_of_other_shapes(message, ask):
    assert asked_of(message) == ask


@pytest.mark.parametrize("ask", ["Show me my notes per week", "What did I write about the garden", "When is the dentist"])
@pytest.mark.parametrize("after", [", please", ", thanks", ", cheers", "? Thank you so much!", ", ok", "; well,"])
def test_a_courtesy_after_the_ask_is_no_part_of_the_reading(ask, after):
    assert asked_of(ask + after).startswith(ask)


@pytest.mark.parametrize("message", WHOLE)
def test_a_message_whose_background_is_part_of_the_ask_is_left_whole(message):
    assert asked_of(message) == message


def _said(client, question: str) -> str:
    return re.sub(r"\W+", " ", client.post("/chat", json={"question": question}).json()["ai_response"]).strip()


@pytest.mark.parametrize("ask, told", [(ask, TOLD[i % len(TOLD)]) for i, ask in enumerate(ASKS)])
def test_the_answer_is_the_bare_questions_own(client, ask, told):
    for note in NOTES:
        made = client.post("/entries", json={"content": note})
        assert made.status_code == 201
    assert _said(client, told.format(ask)) == _said(client, ask)


def test_what_was_typed_is_kept_for_the_model_and_the_saved_turn(session):
    from tessellate.api import chat_service
    from tessellate.api.chat_request import ChatRequest

    typed = TOLD[0].format(ASKS[0])
    body = ChatRequest(question=typed)
    chat_service._begun(body, session)
    assert (body.question, body.raw_question) == (ASKS[0], typed)
