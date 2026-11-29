"""Extra social lines for the natural and professional voices.

Split out of `composer_tables` to keep it under its size cap; nothing here is logic.
"""

from __future__ import annotations

NATURAL_ADDED: dict[str, list] = {
 'morning': ['Good morning. Need to find anything today?'],
 'compliment': ['I try my best. Anything else to check?',
                "Thanks. Ask away when you're ready.",
                "That's very kind. What's next on the agenda?",
                'I appreciate it. Anything else I can find?',
                'Glad I could help. Want me to dig up anything else?',
                "You're too kind. What else can we find in your notes?",
                'Thank you. Ready for the next question whenever you are.'],
 'insult': ['Ouch, sorry about that. Try asking it another way?',
            "My bad. I'll try to do better. What should we look up?",
            "Sorry. Let's try again. What are we looking for?",
            'Sorry to let you down. How about we try searching another way?',
            "I'll take the hit. What should we look for instead?",
            "My apologies. Let's see if we can get it right this time."],
 'emotion': ['I hear you. Take your time. What can I help you find?',
             "Got it. I'm here when you're ready to check your notes.",
             "That's completely understandable. Let me know what you want to look up.",
             "I'm sorry to hear that. Whenever you're ready, I'm here.",
             'Take a breath. Let me know when you need to search for something.',
             "I understand. Let's focus on what we can find in your notes.",
             'It happens to the best of us. What can I look up for you?',
             "I've got you covered. What do you need from your notes?"],
 'how': ["I'm doing great, thanks for asking. What should we search for?",
         "Everything's running smoothly here. What's on your mind?",
         "I'm well. Let's dive into your notes.",
         'Doing good. Ready to find whatever you need.'],
 'sorry': ["It's all good. Let's try again.",
           "Don't worry about it. What can I find for you?",
           'No worries at all. What should we search for?',
           "It's fine, really. Let me know what you need.",
           "All good. Let's move on to the next search."],
 'laugh': ["Haha, right? Anyway, what's next?",
           "Glad you're amused. What should we look at now?",
           'Heh. Let me know if you need me to find anything else.',
           'Always good for a laugh. Ready for the next question?'],
 'reaction': ['Indeed. Anything else you want me to search?',
              'Totally. Want to check anything else?',
              'Yep. What else can I dig up?',
              'I know, right? What should we look for next?'],
 'confused': ["I didn't quite catch that. Could you phrase it differently?",
              "I'm a bit lost. Can you try asking in another way?",
              "I'm not sure I understand. Could you rephrase?"],
 'ack': ['Got it. What else?',
         'Okay. Let me know what you need.',
         'Acknowledged. Ready when you are.',
         'Alright. What should we look for now?'],
 'who': [("I'm your assistant for searching notes. Ask me a question and I'll find the answer in your "
         'records.')],
 'about_app': [("I'm designed to retrieve answers directly from your notes. Ask me anything you've recorded, "
               "and I'll find it.")]}

PROFESSIONAL_ADDED: dict[str, list] = {
 'morning': ['Good morning. What would you like to check first?',
             'Good morning. Need to find anything today?'],
 'compliment': ['Thank you. Is there anything else you would like to review?',
                'I appreciate the feedback. What would you like to review next?'],
 'insult': ['My apologies if the results were unhelpful. How may I improve the search?',
            'I will strive to do better. Please rephrase the question and I will look again.'],
 'emotion': ['Understood. How may I assist you with your notes?',
             'Noted. What would you like to review today?']}
