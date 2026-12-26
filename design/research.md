# What the Mosaic rests on

Found by web search on 26 Dec 2026; summaries, not a reading of every paper.

| Finding | Source | Design move |
| --- | --- | --- |
| People navigate to their own files first and search when that fails | [Bergman and Whittaker](https://academic.oup.com/mit-press-scholarship-online/book/22884) | A place for every note; search as a second route |
| Freely placed documents can use spatial memory | [Data Mountain](https://www.microsoft.com/en-us/research/publication/data-mountain-using-spatial-memory-for-document-management/) | Tiles never move; search dims rather than reorders |
| 3D gave no significant gain over 2D, though people liked it more | [Cockburn and McKenzie](https://www.cs.kent.edu/~jmaletic/cs63903/papers/Cockburn01.pdf) | Stay flat |
| Suggestions from your own files, one line each, while you write | [Rhodes and Maes](https://www.bradleyrhodes.com/Papers/rhodes-jitir-agents-ibmsj-2000.pdf) | Margin whisper, lit tiles |

Not shown by these: that this layout helps with thousands of notes. Test that first:
ten people, their own notes, find a note from three weeks ago, Mosaic against the list.

## The wall (prototypes/mosaic.html)

- A note's size says how much is in it; its colour says where it belongs.
- It is placed once. New notes take bare places; nothing reshuffles.
- Find glazes over what does not match, so the answer is seen where it lives.
- Opening a note draws threads to notes sharing rare words, and names the words.
- Invented notes, word matching, no model, nothing saved. Untested on people.
- Topics are columns growing from the middle, so they stay whole at any size.
- "Open my folder" lays out your own .md and .txt files in the page; nothing is sent.
  2,000 invented files: 1.7 s to lay, about 0.1 s to open one (headless Chromium, this container).
