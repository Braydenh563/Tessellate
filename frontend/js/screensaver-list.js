// screensaver-list.js: the screensaver's scenes, the one list of them (L-general-4650). The setting's grid, the palette,
// Find anything, Tools and features, Lock's menu and the shuffle read it here; the chat, the AI's tool and the Guide read
// the same lines (ai/screensaver_asks.py), so it is JSON between the brackets. `about` is what a scene is meant to feel
// like, `words` what people call it (a pattern), `own` the choices that change something in it, `files` what draws it, `behind` that it is an animated
// background too (bg-art-scenes.js) and what one frame of it costs there, in milliseconds of script on software drawing.
window.screensaverScenes = [
  {"id": "home", "group": "full", "name": "Companion home", "about": "Coming in from the cold to a room somebody kept warm.", "words": "(?:companion(?:'s)? (?:at )?home|(?:companion(?:'s)? )?(?:room|home))", "own": ["hour", "who", "moves", "colours"], "files": ["home"]},
  {"id": "lake", "group": "full", "behind": 8.5, "name": "Lake", "about": "The last quiet place on a long walk.", "words": "(?:lake|jetty|lakeside|water'?s edge)", "own": ["hour", "who", "moves", "colours"], "files": ["lake"]},
  {"id": "night", "group": "full", "behind": 9.1, "name": "Night hill", "about": "Staying up late to see if anything falls.", "words": "(?:night hill|aurora|northern lights|shooting stars|meteors|camp ?fire|night sky)", "own": ["who", "moves"], "files": ["night"]},
  {"id": "sky", "group": "full", "name": "Notebook constellation", "about": "Drifting through everything you have written, with no words in sight.", "words": "(?:notebook )?(?:constellations?|star map|stars)", "own": ["who", "moves"], "files": ["sky"]},
  {"id": "deep", "group": "full", "behind": 6.3, "name": "Deep water", "about": "Holding your breath and not needing to let it go.", "words": "(?:deep (?:water|sea)|under ?water|under the sea|sea floor|ocean|jellyfish|aquarium)", "own": ["who", "moves"], "files": ["deep"]},
  {"id": "tiles", "group": "full", "behind": 6.0, "name": "Folding tiles", "about": "A courtyard that cannot decide on its floor.", "words": "(?:folding (?:tiles|tessellations?)|tessellations?|courtyard|mosaic)", "own": ["hour", "who", "moves", "colours"], "files": ["tilings", "tiles"]},
  {"id": "paper", "group": "light", "behind": 4.9, "name": "Paper hills", "about": "A pop-up book left open by the window.", "words": "(?:paper(?: cut[- ]?out)? hills|paper(?: cut[- ]?outs?)?|pop[- ]?up book)", "own": ["who", "moves"], "files": ["paper"]},
  {"id": "wash", "group": "light", "behind": 8.2, "name": "Watercolour", "about": "Watching paint find its own way.", "words": "(?:water ?colou?rs?|paint(?:ing)?)", "own": ["moves"], "files": ["wash"]},
  {"id": "relief", "group": "light", "behind": 3.6, "name": "Pale tiles", "about": "Morning light moving over plaster.", "words": "(?:pale (?:tiles|tessellations?)|plaster|relief)", "own": ["moves", "colours"], "files": ["tilings", "relief"]},
  {"id": "clock", "group": "saver", "name": "Clock", "about": "The time, and the dark.", "words": "(?:just )?(?:plain |simple )?clock(?: face)?", "own": ["colours"], "files": ["savers"]},
  {"id": "line", "group": "saver", "name": "One line", "about": "A single thought, taking its time.", "words": "(?:one|1|single|slow) line", "own": ["colours"], "files": ["savers"]},
  {"id": "logo", "group": "saver", "name": "Logo", "about": "Three tiles, settling somewhere new each minute.", "words": "(?:app )?(?:logo|emblem)", "own": [], "files": ["savers"]},
  {"id": "still", "group": "saver", "name": "Still picture", "about": "A postcard from one of the places, changed every five minutes.", "words": "(?:companion (?:at rest|resting|asleep|sleeping)|(?:companion )?at rest|still(?: picture)?|postcards?)", "own": ["hour", "who"], "files": ["savers"]},
  {"id": "dim", "group": "saver", "name": "Dark room", "about": "One ember left in the hearth.", "words": "(?:dark room|embers?|dim(?:med)? screen|dark screen)", "own": [], "files": ["savers"]}
];
