// avatars-mood.js: what a name reads as (the lexicon and `nameMood`)
// Carved out of avatars.js (L-world-class-1029): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NAME_MARK_EYEWEAR_KINDS, NAME_MARK_FACE_KINDS, NAME_MARK_FOODS, NAME_MARK_HAIR_ALIASES, NAME_MARK_HAIR_KINDS, NAME_MARK_HAIR_TONE_KINDS, NAME_MARK_HAT_KINDS, NAME_MARK_HEAD_KINDS, NAME_MARK_SKIN_KINDS, nameMarkLookLean, nameMarkOwnFor, nameMarkSlot } = K;
  const NAME_MOOD_LEXICON = {
    moods: {
      happy: "happy happily cheer* jolly joy joyful glad merry upbeat optimis* bubbly friendly kind sweet delight* sunny sunshine smile* smiley smiling cheery chipper jovial rainbow* sun hopeful wholesome",
      excited: "excit* exita* hyper* eager* enthus* thrill* energ* zeal* manic stoked ecstatic giddy pumped wired peppy coffee* espresso* caffein* rocket* sparkl* glitter* party partying hype hyped yay woo woohoo wahoo yeet",
      sad: "sad sadly sadness depress* gloom* melanch* mope mopey sorrow* weep* crying cries miser* lonely forlorn glum morose pessim* emo heartbr* tragic* despair* dejected rain rainy raincloud* cloudy drizzl* blues oof rip sob sobbing",
      angry: "angry anger angrily grump* cranky furious rage raging irate mad grouch* hostile bitter annoy* irritab* livid fuming salty cantankerous storm* thunder* fire fiery flame* blaze* volcan* spicy",
      dramatic: "dramat* theatric* melodram* overact* flamboy* diva extra histrion* operatic shakespear* bard",
      surprised: "surpris* shock* astonish* amaz* startl* stunned gobsmack* flabbergast* awestruck ghost* spook* boo",
      sleepy: "sleep* tired drowsy lazy yawn* bored boring weary exhaust* sluggish nap napping snooz* lethargic moon* night* midnight* dream* insomnia* pillow* sloth*",
      nervous: "nervous anxious anxiet* worri* worry panic* paranoi* jitter* shy timid awkward neurotic scared fright* coward* skittish frazzled",
      sly: "sly sneak* mischiev* cunning sarcas* snark* smug cheeky devious trickster rogue sassy cynic* scheming shady ninja* spy spies agent hacker* shadow* gremlin* goblin* raccoon* thief",
      evil: "evil villain* sinister menac* maniac* muaha* mwaha* bwaha* mwuaha* cackl* diabolic* wicked malic* overlord* mastermind* nefarious dastard* supervillain*",
      sick: "sick sickly ill nause* queasy flu covid sneez* feverish fever germ* poorly",
      dead: "dead ded deceased skull* zombie* undead corpse* ghoul* lich skeleton*",
      starstruck: "starstruck star stars superstar* famous celeb* fangirl* fanboy* fan fans idol*",
      cute: "cute cutie smol tiny baby babies bby lil kawaii precious chibi bean",
      drunk: "drunk tipsy wasted hungover boozy sloshed",
      greedy: "rich money cash* greed* banker* billion* million* capitalist* crypto* stonks bitcoin* hustl* moneybag* loaded",
      calm: "calm* wise zen serene stoic* sage patient gentle mellow relax* peace* tranquil tea monk* yoga",
      serious: "serious stern strict formal pedant* logical deadpan dry grave solemn business* lawyer* accountant* judge* doom* void abyss",
      confused: "confus* baffl* bewild* puzzl* clueless perplex* muddled ditzy lost hm hmm um umm uh uhh erm huh",
      laughing: "lol lolol lols lmao* lmfao rofl haha* hehe* hihi* jaja* kek xd funny funnie* joke* joking jester* clown* comed* silly goof* giggl* laugh* chuckl* prank*",
      unimpressed: "meh ugh bleh bruh whatever unimpress* sceptic* skeptic* jaded blase fine okay ok",
      dizzy: "dizzy woozy spinning chaos* chaotic random* glitch* scrambl*",
      hungry: "hungry hunger* starv* sushi* pizza* taco* burger* cake* cookie* donut* doughnut* noodle* ramen* pasta* cheese* bacon* snack* candy candies choco* waffle* pancake* muffin* cupcake* fries dumpling* boba mochi* sandwich* burrito* nacho* bagel* pie toast* peach* mango* banana* berry cherry* foodie* yum yummy nom nomnom",
      cool: "cool coolest chill* rad dude swag boss suave slick shades",
      love: "love* lovely romantic* crush* heart* cupid* valentin* adorable darling sweetheart",
      uwu: "uwu owo nya nyaa",
    },
    animals: {
      panda: "panda*",
      bear: "bear bears teddy grizzl*",
      koala: "koala*",
      mouse: "mouse mice",
      monkey: "monkey* chimp* ape",
      cat: "cat cats kitty kitten* kitteh meow* catto neko",
      fox: "fox foxy foxes",
      wolf: "wolf wolves",
      tiger: "tiger*",
      lion: "lion lions",
      bunny: "bunny bunnies rabbit* hare",
      dog: "dog dogs doggo* puppy puppies pup pupper* woof* corgi*",
      frog: "frog* toad*",
      pig: "pig pigs piggy piglet* oink",
      owl: "owl owls",
      chick: "chick chicks chicken*",
      duck: "duck ducks duckling* quack*",
      bird: "bird birds birb* parrot* robin* sparrow* crow* raven* tweet*",
      hamster: "hamster* gerbil*",
      sheep: "sheep lamb lambs ewe wool* baa",
      cow: "cow cows moo cattle bull bulls",
      deer: "deer reindeer* stag doe fawn* moose elk",
      unicorn: "unicorn*",
      dragon: "dragon* wyvern*",
      dino: "dino* trex raptor* dinosaur*",
      shark: "shark* jaws",
      snake: "snake* serpent* python* viper* cobra* sssnake",
      axolotl: "axolotl*",
      crab: "crab crabs crabby lobster*",
      raccoon: "raccoon* trashpanda*",
      hedgehog: "hedgehog* hedgie spiky",
      sloth: "sloth*",
      capybara: "capybara* capy",
      bee: "bee bees bumble* honeybee*",
      mermaid: "mermaid* siren* merfolk",
      elf: "elf elves elven elvish",
      goblin: "goblin* gremlin*",
      troll: "troll trolls trolling ogre* shrek",
      gnome: "gnome* garden gnome",
      genie: "genie* djinn* jinn",
      mummy: "mummy mummies pharaoh*",
      zombie: "zombie* undead walker",
      minotaur: "minotaur*",
      medusa: "medusa* gorgon*",
      cyclops: "cyclops cyclopes",
      phoenix: "phoenix*",
      yeti: "yeti* bigfoot* sasquatch* abominable",
      penguin: "penguin* pingu",
      ghost: "ghost* spook* boo",
      alien: "alien* ufo martian*",
      octopus: "octopus* octo octopi squid* kraken* cthulhu*",
      bat: "bat bats",
    },
    //: Not every character has hands (the owner: "some can have feet or
    //: tentacles or wings some none at all"). None is the default.
    limbs: {
      tentacles: "octopus* octo octopi squid* kraken* cthulhu* tentacle* jellyfish* eldritch",
      feet: "walker* runner* hiker* dancer* jogger* feet foot* toes sneaker* stomp*",
    },
    props: {
      hat: "wizard* witch* mage magi magician* sorcer* warlock* druid* necroman* enchant* merlin gandalf",
      chefhat: "chef chefs cook cooks baker* cooking",
      glasses: "academic* professor* prof scholar* librarian* teacher* tutor* researcher* historian* editor* critic* analyst* philosoph* linguist* mathemat* boffin* smart",
      squareglasses: "nerd* geek* coder* programmer* developer* dev hipster* techie*",
      monocle: "monocle* posh aristocrat* sophisticat* distinguished",
      goggles: "scientist* chemist* physicist* pilot* aviator* steampunk* welder* inventor* engineer* lab",
      threed: "3d cinema* movie* movies film* retro",
      starglasses: "rockstar* popstar* glam* fabulous",
      heartglasses: "heartbreaker* flirt* casanova",
      visor: "cyber* vr futur* hacker* neon synthwave",
      eyepatch: "pirate* buccaneer* arr arrr",
      crown: "king kings queen* prince princes royal* emperor* empress* monarch* regal duke duchess lord lords",
      tiara: "princess* tiara* pageant*",
      tricorn: "pirate* buccaneer* captain* corsair*",
      cap: "cap caps baseball* skater* skate* sporty jock* athlete* coach* trucker*",
      beanie: "beanie* cozy cosy winter* snowy chilly toque",
      flowercrown: "cottagecore boho* flowerchild* springtime maypole",
      headband: "karate* dojo* sensei* kungfu judo* taekwondo* blackbelt martial* rocky",
      bandana: "bandana* biker* rebel* rambo outlaw* bandit*",
      bow: "bow bows ribbon* coquette",
      beard: "beard* bearded lumberjack* santa hagrid dwarf* grizzled",
      halo: "angel angels angelic saint* guardian* cherub* holy",
      horns: "devil* demon* imp fiend* satan*",
      antenna: "robot* bot bots android* cyborg* droid* machine* automaton* ai",
      moustache: "butler* gentleman gentlemen baron* mustach* moustach* walrus* sir",
      headphones: "headphone* headset* dj music* gamer* gaming podcast* audio* beats",
      fangs: "vampire* vamp dracula* nosferatu",
      rednose: "clown* rudolph reindeer*",
      cowboy: "cowboy* cowgirl* sheriff* yeehaw rodeo* ranch* wrangler*",
      partyhat: "party partying birthday* bday celebrat* fiesta*",
      ninjamask: "ninja*",
      helmet: "astronaut* cosmonaut* spaceman* rocketman",
    },
    //: What the hand does or holds. One hand, one thing: the first named.
    hands: {
      thumbsup: "nice thumbs* thumbsup gg approve* approved goodjob kudos noice",
      peace: "peace* peaceout hippie* namaste",
      wave: "hi hii hey heya hiya hello* howdy greetings welcome* sup yo bye goodbye",
      beer: "beer* brew* ale lager booze* cheers pint* drinks",
      wine: "wine* vino merlot sommelier* classy fancy champagne* prosecco",
      mug: "coffee* espresso* latte* mug cappucc* barista* tea",
      sword: "knight* warrior* samurai* sword* paladin* viking* gladiator* slayer*",
      magnifier: "detective* sherlock* investigat* sleuth* inspector*",
      mic: "karaoke* singer* rapper* mic vocal* diva",
      book: "book* reader* novel* poet* writer* author* bookworm* storyteller*",
      phone: "influencer* selfie* tiktok* texting doomscroll* insta* phone*",
      flower: "flower* garden* bloom* blossom* florist* daisy* sunflower* petal*",
      pizza: "pizza*",
      donut: "donut* doughnut*",
      sushi: "sushi* nigiri* sashimi* onigiri* maki",
      balloon: "balloon*",
      tableflip: "tableflip* flip flipping ragequit",
      controller: "gamer* gaming xbox* playstation* ps5 nintendo* switch controller* joystick* gamepad* esports",
      pickaxe: "craft* miner* mining minecraft* pickaxe* digger*",
      axe: "axe axes lumberjack* woodcutter*",
      hammer: "hammer* thor builder* carpenter* blacksmith* smith mjolnir",
      blaster: "blaster* sniper* gunner* gunslinger* shooter* fps pewpew gun guns trigger* laser*",
      bow: "archer* archery hunter* legolas robinhood katniss arrow*",
      wand: "wand* wizard* spellcaster* sorcer* harrypotter hogwarts",
      fishingrod: "fisher* fishing angler* fisherman",
      paintbrush: "artist* painter* paint* picasso bobross",
      spear: "spear* spartan* lancer* pike pikeman javelin* hoplite*",
      trident: "trident* poseidon neptune merman mermaid* aquaman",
    },
    //: What the shoulders wear (the owner: "regular girls or guys, office,
    //: street attire"). A word picks it; otherwise the style below does.
    outfits: {
      suit: "office* corporate* business* ceo cfo cto boss manager* lawyer* banker* accountant* consultant* intern* clerk* executive* suit suits",
      hoodie: "street* hoodie* hypebeast* drip urban* skater* rapper* gamer* hacker* coder*",
      dress: "dress* gown* prom ball elegant fancy",
    },
    //: Which wings, when a name has them: seven kinds, each drawn its own way.
    wings: {
      angel: "angel angels angelic cherub* seraph* dove* pegasus* holy",
      bird: "bird birds birb* feather* parrot* robin*",
      phoenix: "phoenix*",
      dragon: "dragon* wyvern*",
      bat: "bat bats demon* gargoyle*",
      fairy: "fairy fairies faerie* pixie* sprite*",
      bee: "bee bees bumble* wasp* honeybee*",
      butterfly: "butterfl* moth moths",
    },
    //: Flavours stack on whatever mood the name set: "wink" winks, "ahhhh"
    //: screams, "cooked" sweats. A name that says five things gets all five.
    flavours: {
      wink: "wink winks winking winky",
      scream: "ah aah ahh scream* yell* shriek* help",
      doomed: "cooked doomed cursed rip finished panick* yikes",
      blush: "blush* flustered shy",
    },
    intensifiers: "overly very extremely super ultra really totally too so mega incredibly absurdly wildly insanely ridiculously deeply utterly perpetually chronically hella terribly awfully massively most",
  };

  //: `plain` reads the words alone, with nothing the person picked: what a new Shuffle asks so it leaves alone what the name said.
  function nameMood(name, { plain = false } = {}) {
    const raw = String(name || "").trim();
    const own = plain ? null : K.nameMarkDressed(nameMarkOwnFor(raw), raw);
    const variant = Number(own?.variant) || 0;
    const result = {
      mood: null, intense: false, animal: null, props: [], flavours: [], hand: null, limbs: null, mutant: null,
      wing: null, look: null, cues: [],
      style: { smile: "smile", eyes: "dot", features: [], nose: null, hair: null, hairColour: 0, hairTone: null, skin: null, accessories: [], outfit: null, outfitColour: 0 },
      source: "seed",
    };
    if (!raw) return result;
    //: One parsed table per page, not per mark: the lexicon is fixed.
    if (!nameMood.table) {
      const parse = (text) =>
        text.split(/\s+/).filter(Boolean).map((entry) => {
          const stem = entry.replace(/\*$/, "");
          //: A prefix needs four letters under it; a shorter one is exact.
          return { stem, prefix: entry.endsWith("*") && stem.length >= 4 };
        });
      const group = (table) =>
        Object.entries(table).map(([key, text]) => ({ key, entries: parse(text) }));
      nameMood.table = {
        moods: group(NAME_MOOD_LEXICON.moods),
        animals: group(NAME_MOOD_LEXICON.animals),
        props: group(NAME_MOOD_LEXICON.props),
        flavours: group(NAME_MOOD_LEXICON.flavours),
        hands: group(NAME_MOOD_LEXICON.hands),
        limbs: group(NAME_MOOD_LEXICON.limbs),
        wings: group(NAME_MOOD_LEXICON.wings),
        outfits: group(NAME_MOOD_LEXICON.outfits),
        intensifiers: new Set(NAME_MOOD_LEXICON.intensifiers.split(/\s+/)),
      };
    }
    const table = nameMood.table;
    const words = raw
      .replace(/([a-z])([A-Z])/g, "$1 $2")
      .replace(/([A-Za-z])(\d)/g, "$1 $2")
      .replace(/(\d)([A-Za-z])/g, "$1 $2")
      .toLowerCase()
      .split(/[^a-z0-9]+/)
      .filter(Boolean);
    //: A stretched word is still the word: "happyyyy" is happy, "sooo" is so,
    //: "hmmmm" is hm. Only a run of three or more is squeezed, so "cool" and
    //: "happy" keep their own double letters.
    const forms = words.map((word) => {
      const squeezed = word.replace(/(.)\1{2,}/g, "$1");
      return squeezed === word ? [word] : [word, squeezed];
    });
    const letters = raw.toLowerCase().replace(/[^a-z]/g, "");
    //: Where a group's keywords first hit the name. `at` ranks a whole-word
    //: match ahead of every glued one (the mood and the hand take the
    //: earliest); `order` is the plain place in the name, word by word and
    //: letter by letter, which is what ranks the visual cues below.
    //:
    //: The glued-name scan looks inside one word at a time: a prefix stem
    //: anywhere in it, an exact stem only where the word ends, so
    //: "sushilord" is a lord and "cooked" is not a cook (the owner's "ur
    //: cooked buddy" wore a chef's hat until this). Only stems of four
    //: letters and up, and only three letters or more into the word, which
    //: is where a second word glued on would start: "Janice" is not "nice"
    //: and "Clover" is not in love.
    const hitAt = (entries) => {
      let best = null;
      const take = (at, order) => {
        if (!best || at < best.at) best = { at, order };
      };
      for (const { stem, prefix } of entries) {
        forms.forEach((variants, index) => {
          for (const word of variants) {
            if (prefix ? word.startsWith(stem) : word === stem) take(index * 1000, index * 1000);
            else if (stem.length >= 4 && word.length > stem.length) {
              const off = prefix ? word.indexOf(stem) : word.endsWith(stem) ? word.length - stem.length : -1;
              if (off >= 3) take(500000 + index * 1000 + off, index * 1000 + off);
            }
          }
        });
        //: A keyword typed as two words is still the keyword: "rage quit",
        //: "good job", "screw you".
        if (stem.length >= 4 && forms.length > 1 && letters === stem) take(500000, 0);
      }
      return best;
    };
    //: The earliest match wins, by where it sits in the name: "sad happy cat"
    //: is sad, the way a reader takes the first adjective as the character.
    const find = (groups) => {
      let best = null;
      for (const { key, entries } of groups) {
        const hit = hitAt(entries);
        if (hit && (!best || hit.at < best.at)) best = { key, ...hit };
      }
      return best;
    };
    //: Every group that hits, in the order the name says them.
    const findAll = (groups) =>
      groups
        .map(({ key, entries }) => ({ key, ...hitAt(entries) }))
        .filter((hit) => hit.at !== undefined)
        .sort((a, b) => a.order - b.order || a.at - b.at);
    const moodHit = find(table.moods);
    result.mood = moodHit?.key || null;
    //: Every thing the words ask to be seen, with where they said it; the
    //: budget below keeps at most two (`result.cues`).
    const heard = [];
    const hear = (kind, key, order) => {
      if (key && !heard.some((h) => h.kind === kind && h.key === key)) heard.push({ kind, key, order });
    };
    for (const hit of findAll(table.hands)) hear("hand", hit.key, hit.order);
    const limbsHit = find(table.limbs);
    const wingHit = find(table.wings);
    //: **Presentation is your choice, never read from a name** (the owner:
    //: "for my own name 'Brayden' the face reads as feminine, which I don't
    //: want"; before that, "Queen" and "Dude" set it). Your own face takes
    //: Profile, Your look (masculine, feminine or neutral); every other face
    //: takes Settings, Appearance, Face looks; Neutral until either is set.
    //: It picks the hair set, the brows' weight, the jaw and cheeks, lashes,
    //: and whether facial hair is on offer.
    if (own && ["feminine", "masculine"].includes(own.look)) result.look = own.look;
    else if (!(own && own.look === "neutral")) result.look = nameMarkLookLean();
    const animalHit = find(table.animals);
    if (animalHit) hear("animal", animalHit.key, animalHit.order);
    if (wingHit) hear("wing", wingHit.key, wingHit.order);
    if (limbsHit) hear("limbs", limbsHit.key, limbsHit.order);
    for (const hit of findAll(table.props)) hear("prop", hit.key, hit.order);
    const outfitHit = find(table.outfits);
    if (outfitHit) hear("outfit", outfitHit.key, outfitHit.order);
    //: Flavours stack on the mood only where they do not fight it for the
    //: same features, and only one of them is drawn (the owner, on "Uwu wink
    //: wink ahhhhhh ur cooked buddy": "still a little messy"): a wink needs
    //: an open eye to close, a scream takes over the eyes and mouth so it
    //: only draws when no word set the mood, and a sweat drop or a blush
    //: sits beside anything. The first named that fits wins.
    const flavoursHeard = findAll(table.flavours).map((hit) => hit.key);
    if (/;-?\)/.test(raw) && !flavoursHeard.includes("wink")) flavoursHeard.push("wink");
    const shutEyes = ["happy", "sleepy", "calm", "hungry", "laughing", "uwu", "love", "dead", "dizzy", "starstruck", "greedy", "cool"];
    const fits = {
      wink: () => !shutEyes.includes(result.mood),
      scream: () => !moodHit,
      doomed: () => true,
      blush: () => true,
    };
    result.flavours = flavoursHeard.filter((flavour) => fits[flavour]?.()).slice(0, 1);
    //: (╯°□°)╯︵ ┻━┻ has no letters at all, and needs none.
    const flipped = /┻━+┻|╯°□°/.test(raw);
    if (flipped) hear("hand", "tableflip", -2);
    const emojiHands = [
      [/\u{1F44D}/u, "thumbsup"], [/✌/u, "peace"], [/\u{1F44B}/u, "wave"],
      [/[\u{1F37A}\u{1F37B}]/u, "beer"], [/[\u{1F377}\u{1F942}]/u, "wine"], [/☕/u, "mug"],
      [/[⚔\u{1F5E1}]/u, "sword"], [/[\u{1F50D}\u{1F50E}]/u, "magnifier"], [/\u{1F3A4}/u, "mic"],
      [/[\u{1F4DA}\u{1F4D6}]/u, "book"], [/\u{1F4F1}/u, "phone"], [/[\u{1F338}\u{1F339}\u{1F337}\u{1F33B}]/u, "flower"],
      [/\u{1F355}/u, "pizza"], [/\u{1F369}/u, "donut"], [/\u{1F388}/u, "balloon"], [/\u{1F363}/u, "sushi"],
      [/\u{1F3AE}/u, "controller"], [/⛏/u, "pickaxe"], [/\u{1FA93}/u, "axe"], [/\u{1F528}/u, "hammer"],
      [/\u{1F52B}/u, "blaster"], [/\u{1F3F9}/u, "bow"], [/\u{1FA84}/u, "wand"], [/\u{1F3A3}/u, "fishingrod"],
      [/[\u{1F58C}\u{1F3A8}]/u, "paintbrush"],
    ];
    if (!heard.some((h) => h.kind === "hand")) {
      for (const [pattern, hand] of emojiHands) {
        if (pattern.test(raw)) {
          hear("hand", hand, 900000);
          break;
        }
      }
    }
    //: Nobody flips a table calmly.
    if (heard.some((h) => h.key === "tableflip")) {
      result.mood = "angry";
      result.intense = true;
    }
    result.intense = result.intense || forms.some((variants) => variants.some((word) => table.intensifiers.has(word)));
    if (result.mood || heard.length) result.source = "words";

    //: Layer three, how it is typed. Read even when the words spoke, for the
    //: intensity ("Happy!!!"), and for the mood only when they did not.
    let hinted = null;
    const hint = (mood) => {
      if (!hinted) hinted = mood;
    };
    const emoji = [
      [/[\u{1F634}\u{1F4A4}\u{1F971}]/u, "sleepy"],
      [/[\u{1F60D}\u{1F970}\u{1F618}\u{2764}\u{1F495}\u{1F496}]/u, "love"],
      [/[\u{1F622}\u{1F62D}\u{1F61E}\u{1F614}\u{2639}\u{1F641}]/u, "sad"],
      [/[\u{1F620}\u{1F621}\u{1F92C}\u{1F4A2}]/u, "angry"],
      [/[\u{1F62E}\u{1F632}\u{1F631}\u{1F92F}]/u, "surprised"],
      [/\u{1F60E}/u, "cool"],
      [/\u{1F608}/u, "evil"],
      [/[\u{1F480}\u{2620}]/u, "dead"],
      [/[\u{1F922}\u{1F92E}\u{1F912}\u{1F927}]/u, "sick"],
      [/[\u{1F602}\u{1F923}\u{1F921}]/u, "laughing"],
      [/[\u{1F31F}\u{2B50}]/u, "starstruck"],
      [/\u{1F97A}/u, "cute"],
      [/\u{1F60F}/u, "sly"],
      [/[\u{1F911}\u{1F4B0}\u{1F4B8}]|\$\$/u, "greedy"],
      [/[\u{1F60B}\u{1F924}\u{1F363}\u{1F355}\u{1F354}\u{1F369}\u{1F370}]/u, "hungry"],
      [/[\u{1F914}\u{1F615}\u{2753}]/u, "confused"],
      [/\u{1F929}/u, "starstruck"],
      [/[\u{1F389}\u{2728}\u{26A1}\u{1F973}]/u, "excited"],
      [/[\u{1F600}\u{1F603}\u{1F604}\u{1F601}\u{1F642}\u{1F60A}\u{263A}]/u, "happy"],
    ];
    for (const [pattern, mood] of emoji) if (pattern.test(raw)) hint(mood);
    const emojiCreatures = [
      [/\u{1F43C}/u, "panda"], [/\u{1F431}/u, "cat"], [/\u{1F436}/u, "dog"], [/\u{1F430}/u, "bunny"],
      [/\u{1F98A}/u, "fox"], [/\u{1F43B}/u, "bear"], [/\u{1F438}/u, "frog"], [/\u{1F437}/u, "pig"],
      [/\u{1F989}/u, "owl"], [/\u{1F47B}/u, "ghost"], [/\u{1F47D}/u, "alien"], [/\u{1F427}/u, "penguin"],
    ];
    if (!heard.some((h) => h.kind === "animal")) {
      for (const [pattern, animal] of emojiCreatures) {
        if (pattern.test(raw)) {
          hear("animal", animal, 900000);
          break;
        }
      }
    }
    const emojiProps = [
      [/\u{1F916}/u, "antenna"], [/\u{1F451}/u, "crown"], [/\u{1F9D9}/u, "hat"], [/\u{1F913}/u, "glasses"],
      [/\u{1F608}/u, "horns"], [/\u{1F921}/u, "rednose"], [/\u{1F9DB}/u, "fangs"], [/\u{1F920}/u, "cowboy"],
      [/\u{1F973}/u, "partyhat"], [/\u{1F977}/u, "ninjamask"], [/\u{1F97D}/u, "goggles"], [/\u{1F9D0}/u, "monocle"],
    ];
    emojiProps.forEach(([pattern, prop], i) => {
      if (pattern.test(raw)) hear("prop", prop, 900001 + i);
    });
    const emoticons = [
      [/>:\(|>:-\(/, "angry"],
      [/:-?\)|\(:|\^_?\^|=\)/, "happy"],
      [/:-?\(|T_T|;_;|=\(/, "sad"],
      [/:-?D|\bx-?D\b/i, "excited"],
      [/:-?[Pp]\b|:-?[Pp]$/, "hungry"],
      [/:-?[Oo]\b|:-?[Oo]$|\b[oO]_[oO]\b/, "surprised"],
      [/-_-|\bz{3,}\b/i, "sleepy"],
      [/;-?\)/, "sly"],
      [/<3/, "love"],
      [/\b[B8]-?\)/, "cool"],
      [/^x+X|X+x+$/, "sly"],
    ];
    for (const [pattern, mood] of emoticons) if (pattern.test(raw)) hint(mood);
    //: A number a handle carries only nudges the seeded variety (it is in
    //: the hash); the few that mean something lean the mood, and none of them
    //: adds a thing to wear (the owner: "Sushicraft563").
    const numbers = { 666: "sly", "007": "cool", 404: "confused", 1337: "sly", 9000: "excited", 420: "calm" };
    for (const word of words) {
      if (!numbers[word]) continue;
      hint(numbers[word]);
      if (word === "9000") result.intense = true;
    }
    if (/\.\.\.|…/.test(raw)) hint("sleepy");
    if (/\?\s*$/.test(raw)) hint("confused");
    const bangs = (raw.match(/!/g) || []).length;
    if (bangs) hint("excited");
    if (bangs >= 2) result.intense = true;
    const capitals = raw.replace(/[^A-Za-z]/g, "");
    //: Shouting is three capitals or more and no lower case at all; "AI" and
    //: "DJ" are initials, not raised voices.
    if (capitals.length >= 3 && capitals === capitals.toUpperCase()) {
      result.intense = true;
      hint("excited");
    }
    if (!result.mood && hinted) {
      result.mood = hinted;
      if (result.source === "seed") result.source = "hint";
    } else if (result.source === "seed" && (heard.length || result.intense)) {
      result.source = "hint";
    }

    //: **Names that make no sense** (the owner: "can you improve or expand it
    //: even more for names which just make no sence haha??"). When neither the
    //: words nor the typing said anything, the letters themselves still can:
    //: a held key is a scream ("aaaaaaa"), a run along one keyboard row is a
    //: dizzy mash ("asdfgh"), and a handle nobody could pronounce (no vowels,
    //: five consonants in a row, or letters and digits shuffled together) is
    //: a little mutant whose traits come from its characters. That last idea
    //: is helixlabs's (the owner's own MIT project, sketch.js): sum each
    //: character's code times its position, so order matters, and let that
    //: number decide the species. Here it decides how many eyes, whether they
    //: are googly or on stalks, how many spots, and whether there are fangs.
    if (!result.mood && !heard.some((h) => h.kind === "animal" || h.kind === "prop") && letters.length >= 3) {
      const compact = raw.toLowerCase().replace(/[^a-z0-9]/g, "");
      const digits = compact.replace(/[a-z]/g, "").length;
      const mash = /asdf|sdfg|dfgh|fghj|ghjk|hjkl|qwer|wert|erty|rtyu|tyui|yuio|uiop|zxcv|xcvb|cvbn|vbnm|jkjk|fjfj/;
      const unsayable =
        !/[aeiouy]/.test(letters) || /[^aeiouy]{5,}/.test(letters) || (digits >= 2 && compact.length <= 8 && /[a-z]\d[a-z]/.test(compact));
      if (/([a-z])\1{3,}/.test(letters) && new Set(letters).size <= 2) {
        result.mood = "surprised";
        result.intense = true;
        result.source = "nonsense";
      } else if (mash.test(letters)) {
        result.mood = "dizzy";
        result.source = "nonsense";
      } else if (unsayable) {
        let mix = 0;
        for (let i = 0; i < compact.length; i += 1) mix += compact.charCodeAt(i) * (i + 1);
        const pick = (n) => {
          mix = Math.imul(mix ^ (mix >>> 7), 2654435761) >>> 0;
          return mix % n;
        };
        result.mutant = {
          eyes: [1, 2, 3, 1, 3, 2][pick(6)],
          googly: pick(3) === 0,
          stalks: pick(4) === 0,
          spots: pick(5),
          spotAt: pick(6),
          fangs: pick(3) === 0,
        };
        //: And its own limbs, or none: a mutant is the one character the
        //: letters alone may give wings.
        result.limbs = [null, "feet", "tentacles", "wings-bug", "wings-bat", null][pick(6)];
        if (result.limbs === "wings-bug") result.wing = ["fairy", "bee", "butterfly"][pick(3)];
        if (result.limbs === "wings-bat") result.wing = ["bat", "dragon"][pick(2)];
        result.source = "nonsense";
      }
    }

    //: **The budget** (the owner: "refine the avatar generation as it is
    //: still a little messy ... 'Sushicraft563', 'SushiLord'"). What the
    //: words asked to be seen is ranked by salience (a species first, then
    //: the things worn and held in the order the name says them, then food)
    //: and at most two are kept, one per slot: one head item, one face
    //: item, one held item, one body item (an outfit a word names, wings,
    //: feet, tentacles). A second claim on a full slot is dropped, except
    //: sushi, which goes in the hair as a clip when the hand is already
    //: full. So "Sushicraft563" holds a pickaxe with sushi in its hair,
    //: "SushiLord" wears a crown and holds sushi, and a handle that names
    //: five costumes wears two of them. Wings or tentacles that the species'
    //: own word brought ("Busy bee", "Kraken") are the species, not a cue.
    const species = heard.find((h) => h.kind === "animal") || null;
    const implied = (h) => species && (h.kind === "wing" || h.kind === "limbs") && h.order === species.order;
    const ranked = heard
      .filter((h) => !implied(h))
      .map((h) => ({ ...h, slot: nameMarkSlot(h.kind, h.key), rank: h.kind === "animal" ? 0 : h.kind === "hand" && NAME_MARK_FOODS.includes(h.key) ? 2 : 1 }))
      .sort((a, b) => a.rank - b.rank || a.order - b.order);
    const taken = {};
    const kept = [];
    for (const cue of ranked) {
      if (kept.length >= 2) break;
      if (taken[cue.slot]) {
        if (cue.key === "sushi" && !taken.head) {
          taken.head = { ...cue, kind: "prop", key: "sushiclip", slot: "head" };
          kept.push(taken.head);
        }
        continue;
      }
      taken[cue.slot] = cue;
      kept.push(cue);
    }
    result.animal = taken.species?.key || null;
    result.props = kept.filter((c) => c.kind === "prop").map((c) => c.key);
    result.hand = taken.held?.key || null;
    result.cues = kept.map((c) => c.key);
    if (!result.mutant) {
      const worn = (kind) => kept.find((c) => c.kind === kind)?.key || heard.find((h) => h.kind === kind && implied(h))?.key || null;
      result.wing = worn("wing");
      result.limbs = worn("limbs");
      const wingLimbs = { angel: "wings-feather", bird: "wings-feather", dragon: "wings-bat", bat: "wings-bat", fairy: "wings-bug", bee: "wings-bug", butterfly: "wings-bug" };
      if (result.wing && !result.limbs) result.limbs = wingLimbs[result.wing];
    }
    const wornOutfit = kept.find((c) => c.kind === "outfit")?.key || null;

    //: Some creatures come with a temperament when the name gives none.
    const temperament = {
      sloth: "sleepy", capybara: "calm", shark: "sly", snake: "sly", hedgehog: "nervous",
      goblin: "sly", troll: "angry", zombie: "sick", mummy: "sleepy", medusa: "evil", genie: "happy", gnome: "happy",
    };
    if (!result.mood && temperament[result.animal]) result.mood = temperament[result.animal];

    //: Layer four: the name's own hash picks a personality. FNV-1a, the same
    //: family `nameMark` uses, seeded differently so the two draws are
    //: independent of each other. Only friendly ones (the owner, on his own
    //: name: a plain name gets "a clean, appealing default character"): plain,
    //: happy, calm, a little excited or cute. Never sly, sleepy, nervous,
    //: lovestruck or in sunglasses, which read as a claim about a person that
    //: their name never made.
    if (!result.mood) {
      let h = (2166136261 ^ 0x9e3779b9 ^ Math.imul(variant, 0x27d4eb2d)) >>> 0;
      for (const ch of raw.toLowerCase()) {
        h ^= ch.codePointAt(0);
        h = Math.imul(h, 16777619) >>> 0;
      }
      h ^= h >>> 15;
      h = Math.imul(h, 2246822507) >>> 0;
      h ^= h >>> 13;
      const pool = [null, null, "happy", "happy", "calm", "calm", "excited", "cute"];
      result.mood = pool[(h >>> 0) % pool.length];
    }
    //: **The face's own style**, for every name: which smile, which small
    //: features (the owner: "there can be variations of types of smiles and
    //: other features as well"). A third hash of the name, so it is stable
    //: and independent of both the colours and the personality.
    let sh = (2166136261 ^ 0x85ebca6b ^ Math.imul(variant, 0x165667b1)) >>> 0;
    for (const ch of raw.toLowerCase()) {
      sh ^= ch.codePointAt(0);
      sh = Math.imul(sh, 16777619) >>> 0;
    }
    const roll = (n) => {
      sh ^= sh >>> 13;
      sh = Math.imul(sh, 3266489917) >>> 0;
      sh = (sh ^ (sh >>> 16)) >>> 0;
      return sh % n;
    };
    const smiles = ["smile", "grin", "toothy", "lopsided", "bigD", "cat3", "smile", "grin"];
    result.style.smile = smiles[roll(smiles.length)];
    //: One small feature at most: a beauty mark or a blush.
    const feature = [null, null, "blush", "mole", null, "blush"][roll(6)];
    if (feature) result.style.features.push(feature);
    result.style.nose = [null, null, "dot", "button"][roll(4)];
    result.style.eyes = ["dot", "dot", "oval", "anime", "button", "starry", "dot", "sparkle"][roll(8)];
    //: Hair (the owner: "some feminine ones definitely (a lot more ones), and
    //: masculine ones as well", then "they look a bit too mundane now"),
    //: always one style, and the presentation picks the set: bold cuts
    //: (an undercut, spikes, a mohawk, slicked back, a buzz with a line) for
    //: masculine, long, waves, curls and a messy fringe for feminine, and
    //: for Neutral the ones that read as either.
    const feminineHair = ["long", "waves", "bob", "bun", "ponytail", "longcurls", "curtains", "fringe", "wavy", "locs"];
    const masculineHair = ["crop", "sweep", "quiff", "messy", "undercut", "spiky", "mohawk", "slick", "buzzline", "curls", "locs"];
    const anyHair = ["crop", "sweep", "curtains", "messy", "curls", "wavy", "locs", "undercut", "fringe", "spiky"];
    const pool = result.look === "feminine" ? feminineHair : result.look === "masculine" ? masculineHair : anyHair;
    result.style.hair = pool[roll(pool.length)];
    //: Which of the skin's hair colours (`NM_CHAR_SKINS`), by index.
    result.style.hairColour = roll(12);
    if (result.look === "feminine") result.style.features.push("lashes");
    //: **Character** (the owner: "more character, less stock ... no two
    //: sample names should read the same"). Beside the hair, a face gets
    //: traits from the name's hash, each from its own family and each only
    //: where the budget has room: something on the head (a beanie, a cap,
    //: headphones, a hood), eyewear (round glasses, shades), a small accent
    //: (freckles, a scar through one brow, one earring, a plaster on the
    //: nose), attitude (a smirk, a raised brow) and, for a masculine face,
    //: facial hair (stubble, a short beard, a moustache). A name the words
    //: said nothing about gets two; a name whose words already dressed it
    //: gets one more at most, and never one that takes a slot.
    const families = [
      ["head", 0.45, ["beanie", "cap", "headphones", "hood"]],
      ["face", 0.5, ["glasses", "shades"]],
      ["accent", 0.8, ["freckles", "scar", "earring", "plaster"]],
      ["attitude", 0.85, ["smirk", "raisedbrow"]],
      ["facial", result.look === "masculine" ? 0.7 : 0, ["stubble", "shortbeard", "moustache"]],
    ];
    const drawn = families
      .map(([family, weight, kinds]) => ({ family, score: weight * (roll(1000) + 1), kind: kinds[roll(kinds.length)] }))
      .filter((t) => t.score > 0)
      .sort((a, b) => b.score - a.score);
    const traitRoom = kept.length ? 1 : 2;
    result.style.traits = [];
    for (const trait of drawn) {
      if (result.style.traits.length >= traitRoom) break;
      const slot = trait.family === "head" ? "head" : trait.family === "face" || trait.family === "facial" ? "face" : null;
      if (slot && (kept.length || taken[slot] || result.animal || result.mutant)) continue;
      if (slot) taken[slot] = { kind: "trait", key: trait.kind };
      if (trait.family === "head" || trait.family === "face") result.props.push(trait.kind);
      else if (trait.family === "facial") result.style.accessories.push(trait.kind);
      else if (trait.kind === "freckles" && !result.style.features.includes("freckles")) result.style.features.push("freckles");
      else if (trait.family === "accent" || trait.family === "attitude") result.style.features.push(trait.kind);
      result.style.traits.push(trait.kind);
    }
    //: Everyday clothes for everyone a word does not dress: a T-shirt, a
    //: hoodie, a shirt and tie, a blazer, a jumper, a scoop neck with a
    //: necklace. The pool leans the way the hair does.
    const feminineWear = ["scoop", "scoop", "tee", "sweater", "blazer", "hoodie"];
    const masculineWear = ["tee", "hoodie", "collar", "blazer", "sweater", "suit"];
    const anyWear = ["tee", "hoodie", "scoop", "collar", "sweater", "blazer", "tee", "hoodie"];
    const wear = result.look === "feminine" ? feminineWear : result.look === "masculine" ? masculineWear : anyWear;
    result.style.outfit = wornOutfit || wear[roll(wear.length)];
    //: Which of the colour pair's two cloth tones.
    result.style.outfitColour = roll(2);
    //: The person's own overrides, last, so they win over every reading.
    //: A key the drawing code does not know is ignored rather than drawn.
    //: The budget's one-per-slot still holds: a chosen hat replaces whatever
    //: else sat on the head, chosen eyewear whatever sat on the face.
    if (own) {
      const pick = (value, known) => (value === "none" ? "none" : known.includes(value) ? value : "");
      const mood = pick(own.mood, Object.keys(NAME_MOOD_LEXICON.moods).concat(["dizzy", "uwu", "laughing", "unimpressed"]));
      if (mood) result.mood = mood === "none" ? null : mood;
      const hair = pick(own.hair, NAME_MARK_HAIR_KINDS.concat(Object.keys(NAME_MARK_HAIR_ALIASES)));
      if (hair) result.style.hair = hair === "none" ? null : NAME_MARK_HAIR_ALIASES[hair] || hair;
      const skin = pick(own.skin, NAME_MARK_SKIN_KINDS);
      if (skin && skin !== "none") result.style.skin = skin;
      const tone = pick(own.hairtone, NAME_MARK_HAIR_TONE_KINDS);
      if (tone && tone !== "none") result.style.hairTone = tone;
      const outfit = pick(own.outfit, K.NM_OUTFIT_KINDS);
      if (outfit) result.style.outfit = outfit === "none" ? null : outfit;
      for (const [key, kinds, slot] of [["hat", NAME_MARK_HAT_KINDS.concat(K.NM_HATS_KNOWN), NAME_MARK_HEAD_KINDS], ["eyewear", NAME_MARK_EYEWEAR_KINDS.concat(K.NM_FACEWEAR_KNOWN), NAME_MARK_FACE_KINDS]]) {
        const chosen = pick(own[key], kinds);
        if (!chosen) continue;
        result.props = result.props.filter((prop) => !slot.includes(prop));
        result.style.accessories = result.style.accessories.filter((one) => !slot.includes(one));
        if (chosen !== "none") result.props.push(chosen);
      }
      const hand = pick(own.hand, K.nmHandKinds());
      if (hand) result.hand = hand === "none" ? null : hand;
      K.nameMarkWear(result, own);
    }
    return result;
  }
  Object.assign(K, { NAME_MOOD_LEXICON, nameMood, nmHandKinds: () => Object.keys(NAME_MOOD_LEXICON.hands).concat(Object.keys(K.NM_HELD)) });
  Object.assign(window, { nameMood });
})();
