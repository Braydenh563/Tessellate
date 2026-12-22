"""A made-up person's notebook for measuring what "Since you wrote this" offers: six pages and newer notes.

Each note is (the pages it truly bears on, its words). The labels were written before the engine was run on them.
"""

TRIP, RECIPE, MEETING, BRIEF, BOOKS, BUDGET = "trip", "recipe", "meeting", "brief", "books", "budget"

PAGES = {
    TRIP: (
        "Japan in April",
        "## Tokyo, days 1 to 4\nStay in Asakusa. Senso-ji early, then Ueno park for the blossom. teamLab on day 3.\n\n"
        "## Kyoto, days 5 to 8\nFushimi Inari at dawn. Arashiyama bamboo grove. Ryokan night in Gion.\n\n"
        "## Getting around\nRail pass for the shinkansen, IC card for the metro.\n\n## Packing\nAdapter not needed. Comfortable shoes, light rain jacket.\n",
    ),
    RECIPE: (
        "Sunday ragu",
        "## Ingredients\nBeef shin, pancetta, soffritto of onion carrot celery, tomato passata, red wine, milk, bay leaf.\n\n"
        "## Method\nBrown the beef in batches. Sweat the soffritto slowly. Deglaze with wine, add passata, simmer four hours.\n\n"
        "## Serving\nTagliatelle and parmesan. Freezes well in portions.\n",
    ),
    MEETING: (
        "Allotment committee meetings",
        "## Plots and waiting list\nTwelve people on the waiting list. Plot 7 and plot 19 look abandoned.\n\n"
        "## Water and troughs\nThe standpipe near the gate leaks. Hosepipe rota for dry weeks.\n\n"
        "## Shed and tools\nShed lock needs replacing. Strimmer is broken.\n\n## Money\nAnnual rent goes up in October.\n",
    ),
    BRIEF: (
        "Volunteer signup app",
        "## Problem\nThe food bank coordinates volunteer shifts in a shared spreadsheet and people double book.\n\n"
        "## Scope\nSign up for a shift, cancel it, reminder the day before. No payments, no chat.\n\n"
        "## Users\nAbout forty volunteers, many over sixty, mostly on phones.\n\n## Risks\nLogin passwords will put people off. Data protection for phone numbers.\n",
    ),
    BOOKS: (
        "Reading list 2026",
        "## Fiction\nPiranesi. The Remains of the Day. A Wizard of Earthsea.\n\n"
        "## History and nature\nThe Silk Roads. Entangled Life, on fungi. SPQR.\n\n## Book club\nWe meet monthly at Hana's. Next pick is undecided.\n",
    ),
    BUDGET: (
        "Household budget",
        "## Fixed bills\nMortgage, council tax, energy, broadband, water, car insurance.\n\n"
        "## Groceries\nAim for 400 a month.\n\n## Savings\nEmergency fund to six months. ISA standing order on payday.\n\n## Big costs this year\nBoiler service, roof repair, the April holiday.\n",
    ),
}

NOTES: list[tuple[tuple[str, ...], str]] = [
    # the trip
    ((TRIP,), "teamLab Planets tickets sell out, book day 3 slot two weeks ahead."),
    ((TRIP,), "Kenji says Fushimi Inari is packed by 8, get there before 6."),
    ((TRIP,), "Ryokan in Gion confirmed for night 6, dinner included, arrive before 6pm."),
    ((TRIP,), "The rail pass went up in price, worth checking whether single shinkansen tickets come out cheaper."),
    ((TRIP,), "Blossom forecast: Tokyo peak 28 March, might miss it at Ueno. Kyoto later, around 5 April."),
    ((TRIP,), "Asakusa hotel emailed, can drop bags from 10am."),
    ((TRIP,), "Add a half day in Nara from Kyoto? The deer and the big Buddha, 45 minutes by train."),
    ((TRIP,), "Suica card can live in the phone wallet now, no need to queue for an IC card."),
    ((TRIP,), "Arashiyama monkey park is just across the bridge from the bamboo grove."),
    # the ragu
    ((RECIPE,), "Ragu tip from Marco: a splash of milk before the wine, not after."),
    ((RECIPE,), "Tried the ragu with beef shin and short rib half and half, much richer."),
    ((RECIPE,), "Four hours was not enough for the shin last time, five and it fell apart properly."),
    ((RECIPE,), "Fennel seed in the soffritto, small pinch, everyone liked it."),
    ((RECIPE,), "Froze six portions of ragu on Sunday, labelled with the date."),
    ((RECIPE,), "The butcher on Hill Street does pancetta in one piece, better than the cubes."),
    ((RECIPE,), "Pappardelle holds the sauce better than tagliatelle."),
    # the allotment
    ((MEETING,), "Standpipe still leaking by the gate, Raj will ring the water company."),
    ((MEETING,), "Plot 19 holder replied, giving it up. Offer it to the top of the waiting list."),
    ((MEETING,), "Bought a new combination lock for the shed, code is in the committee chat."),
    ((MEETING,), "Strimmer repair quoted at 60, a new one is 90."),
    ((MEETING,), "Two more people asked to join the allotment waiting list at the open day."),
    ((MEETING,), "Committee agreed rent stays flat this year after all, review next October."),
    ((MEETING,), "Water butts behind the shed would cut hosepipe use in July."),
    ((MEETING,), "Someone has dumped rubble on plot 7."),
    # the app
    ((BRIEF,), "Food bank coordinator says cancellations on the morning itself are the real pain, can the app text the reserve list."),
    ((BRIEF,), "Showed Margaret the signup sketch on her phone, buttons too small for her."),
    ((BRIEF,), "Magic link by text instead of passwords for the volunteers."),
    ((BRIEF,), "Data protection: we only need first name and phone number, delete after six months of no shifts."),
    ((BRIEF,), "Thursday evening shifts are always double booked in the spreadsheet, good test case."),
    ((BRIEF,), "Could reuse the church's booking tool instead of building the shift signup ourselves."),
    ((BRIEF,), "Reminder the day before should say what to wear and where to park."),
    # the books
    ((BOOKS,), "Finished Piranesi in two sittings. The house will stay with me."),
    ((BOOKS,), "Hana picked Klara and the Sun for book club, meeting on the 14th."),
    ((BOOKS,), "Entangled Life chapter on lichens is astonishing."),
    ((BOOKS,), "Priya recommends The Dawn of Everything after SPQR."),
    ((BOOKS,), "Gave up on The Silk Roads halfway, too many names. Maybe audiobook."),
    ((BOOKS,), "Library has the Earthsea sequel, The Tombs of Atuan, on reserve for me."),
    ((BOOKS,), "Ishiguro interview about The Remains of the Day on the radio, worth a listen before rereading."),
    # the budget
    ((BUDGET,), "Energy bill dropped to 96 a month after the new tariff."),
    ((BUDGET,), "Roofer quoted 1,800 for the repair, wants a third up front."),
    ((BUDGET,), "Boiler service booked, 95, do it before the warranty lapses."),
    ((BUDGET,), "Groceries came to 470 last month, mostly the party."),
    ((BUDGET,), "Car insurance renewal is 612, last year 540. Ring around."),
    ((BUDGET,), "Moved the ISA standing order to the 28th so it follows payday."),
    ((BUDGET, TRIP), "Flights for the April holiday came to 1,450 for both of us, paid from savings."),
    ((BUDGET,), "Broadband contract ends in June, haggle."),
    # nothing to offer: everyday notes, and near misses that share words with a page
    ((), "Dentist moved to Tuesday 9.30."),
    ((), "Mum's birthday: she wants gardening gloves, not another scarf."),
    ((), "The new bakery by the station does a cardamom bun."),
    ((), "Ran 5k in 31 minutes, knee fine."),
    ((), "Passport renewal took only nine days."),
    ((), "Lasagne for Friday: white sauce, spinach, ricotta, bake 40 minutes."),
    ((), "Chicken stock: simmer the carcass with onion and celery, skim, three hours."),
    ((), "Work meeting ran long, the roadmap review moves to next week."),
    ((), "Parents evening: Leo's reading has come on a lot, book bag every day."),
    ((), "The car makes a ticking noise when cold."),
    ((), "Lisbon photos finally backed up to the drive."),
    ((), "Sam's train from York gets in at 6, pick up from the station."),
    ((), "Password for the school portal reset again."),
    ((), "Watched a documentary about octopuses, they taste with their arms."),
    ((), "Order more printer ink and A4."),
    ((), "Neighbour's fence panel came down in the wind."),
    ((), "Yoga moved to the church hall on Mondays."),
    ((), "Idea for a short story: a lighthouse keeper who files the weather."),
    ((), "Return the library books by Friday or pay the fine."),
    ((), "Volunteered to bake for the school fair, two trays of brownies."),
    ((), "New phone holds charge for two days."),
    ((), "Water filter cartridge needs changing, the kettle is scaling up."),
    ((), "Meeting with the bank about Dad's power of attorney, bring both forms."),
    ((), "Tomato seedlings on the windowsill are leggy, move them into more light."),
    ((), "Feeling tired this week, early nights."),
    ((), "Gym membership is 35 a month, cancel if not used by May."),
    ((), "Great ramen place near the office, try the miso one."),
    ((), "Hoover bags: the blue ones, not the white."),
    ((), "Call the council about the green bin that was not collected."),
    ((), "Shoes for the wedding rub at the heel, take them back."),
]

#: A second batch, all near misses, written after the first run and before any change: each shares words with a page
#: and is about something else.
NEAR_MISSES: list[str] = [
    "Chicken soup needs carrots, celery and a bay leaf.",
    "Work sends me to Osaka in June, the office booked the shinkansen from Tokyo.",
    "Office shift cover for Christmas goes in the shared spreadsheet.",
    "School wants volunteers for the Tuesday reading shift.",
    "Dad's allotment in Leeds has a leaking water butt.",
    "Standup: password reminder emails look broken on phones.",
    "Council tax on Mum's flat needs sorting for probate.",
    "Roof of the bike shed at work leaks when it rains.",
    "Spilled red wine on the carpet, milk did nothing.",
    "New ramen place from Tokyo opened in town, book a table.",
    "Bathroom window lock is broken and needs replacing.",
    "Phone insurance is 8 a month, probably not worth it.",
    "Museum exhibition on the Silk Roads closes in May.",
    "Car boot sale Sunday, take the old tools from the shed.",
    "Holiday club for Leo in April costs 120 a week.",
    "The park run route goes past the station gate.",
]

#: Written after the rules above were settled and run once, to report a figure the rules were not fitted to.
HELD_OUT: list[tuple[tuple[str, ...], str]] = [
    ((TRIP,), "Booked the ryokan breakfast in Gion, Japanese style both mornings."),
    ((TRIP,), "Fushimi Inari: allow three hours if we go all the way up."),
    ((TRIP,), "Ueno blossom stalls take cash only."),
    ((TRIP,), "Travel insurance bought for Japan."),
    ((RECIPE,), "Ragu reheats better the next day, make it Saturday."),
    ((RECIPE,), "Skimmed milk split in the sauce, use whole milk with the beef."),
    ((MEETING,), "Allotment AGM moved to the library on the 3rd."),
    ((MEETING,), "Gate standpipe fixed at last, no more leak."),
    ((BRIEF,), "Volunteers say a text the day before is plenty, no email."),
    ((BRIEF,), "Food bank trustees want a demo of the signup app in February."),
    ((BOOKS,), "Started A Wizard of Earthsea, two chapters in."),
    ((BOOKS,), "SPQR is slow going but good on the Gracchi."),
    ((BUDGET,), "Water bill went up to 41 a month."),
    ((BUDGET,), "Emergency fund hit four months today."),
    ((), "Booked the MOT for the 9th."),
    ((), "Leo wants a Pokemon cake, blue icing."),
    ((), "Fix the squeaky stair before the in-laws come."),
    ((), "Red sauce stain came out with cold water."),
    ((), "Phone call with the bank about the card fraud, new one in five days."),
    ((), "Swimming lessons restart after half term."),
    ((), "The library shed its old opening hours, now closed Wednesdays."),
    ((), "Kyoto Garden in Holland Park is lovely for a picnic."),
    ((), "Sunday lunch at Mum's, bring the big dish."),
    ((), "Shift at work swapped with Dee for Friday."),
]

#: A second review's kinds of near miss: a page's own person, place or thing, in a note about something else (another
#: subject, a price, a dream, a neighbour, a sister's, a programme, last year).
ADVERSARIAL: list[str] = [
    "Raj from the allotment is selling his old car, asking 900.",
    "Kenji's band plays in Kyoto Street, the pub, on Friday.",
    "Dreamt the Tokyo ryokan flooded and we slept in Ueno station.",
    "Our neighbour's boiler broke, the roof next door leaks too.",
    "Helped my sister on her allotment plot, her shed lock is rusty.",
    "TV show last night about Kyoto temples and bamboo.",
    "Last year we spent 400 a month on groceries and the roof was fine.",
    "Marco's restaurant charges 18 for beef ragu.",
    "A Wizard of Earthsea poster is 25 at the market.",
    "Margaret from the food bank has a new puppy.",
    "The dog ate a bay leaf and some celery in the garden.",
    "Saw Piranesi prints at the museum gift shop.",
]

#: A third review's kinds, written from its descriptions before anything was measured on them.
THIRD_NEAR: list[str] = [
    "Hana is buying flower seeds for her balcony.",
    "Hana ran the marathon in under four hours.",
    "A new tablet costs 400 this week.",
    "We are not buying the Kyoto sofa from the shop after all.",
    "The school shed does not need a new lock.",
    "Someday we should see Lisbon in April.",
    "The school standpipe by the gate got painted.",
    "My sister's website has a reading list and a book club page.",
    "The TV show built walnut cabinets in a shed.",
]
THIRD_TRUE: list[tuple[tuple[str, ...], str]] = [
    ((BUDGET,), "The plumber can do the boiler service on 14 May."),
    ((BUDGET,), "Booked the roofer to repair the roof on the 3rd."),
    ((TRIP,), "Metro strike in Tokyo on day 3, trains stop at noon."),
    ((MEETING,), "The standpipe is fixed."),
    ((MEETING,), "Two panels on the shed roof are cracked."),
    ((TRIP,), "Not doing the Arashiyama bamboo grove after all, too far."),
]
