# Changelog

All notable changes to Tessellate (formerly MemoryMap AI) are recorded here. The format is loosely
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
project follows a "waves and phases" development history (see the milestones
below). Versioning is `0.x` while the app stabilises.
- **Boards:** what you type straight after placing a sticky or text box lands in it; the first letters were lost, and switched tools.
- **Boards:** a turned sticky, text box or card resizes along its own sides, with the grip under the pointer and the opposite side still; it slid and grew the wrong way.
- **Mind maps:** a topic whose name wraps to more lines makes room at once and its line meets its middle; it covered the topics below it until the map was opened again.
- **Mind maps:** a deleted branch that Undo brings back keeps its place among its siblings; it moved to the end the next time the map was arranged or opened.
- **Mind maps:** Ctrl+D copies a topic with its words (the copy was an empty box), and with several topics selected each copy lands beside its own topic instead of loose on top of the map.
- **Graph:** from the keyboard, Enter on a category selects its notes and on a file opens it, instead of an empty note panel. Escape from a panel, menu or dialog no longer lights an unrelated note, and a right-click menu gives the arrow keys back to the map.
- **Graph:** a document node, a document card in a note and a document made from an unresolved link bring the document up. It loaded behind the tab you were on, so the click looked dead.
- Mind maps: Alt-dragging a topic no longer ends in an error toast (it asked the server to paste nothing: 422).
- Mind maps: a branch let go on the topic it already hangs from goes back where it was picked up (it was saved on top of its parent, and Undo had no step for it).
