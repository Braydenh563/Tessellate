# Changelog

All notable changes to Tessellate (formerly MemoryMap AI) are recorded here. The format is loosely
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
project follows a "waves and phases" development history (see the milestones
below). Versioning is `0.x` while the app stabilises.
- **Graph:** a document node, a document card in a note and a document made from an unresolved link bring the document up. It loaded behind the tab you were on, so the click looked dead.
- Mind maps: Alt-dragging a topic no longer ends in an error toast (it asked the server to paste nothing: 422).
- Mind maps: a branch let go on the topic it already hangs from goes back where it was picked up (it was saved on top of its parent, and Undo had no step for it).
