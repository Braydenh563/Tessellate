# Changelog

All notable changes to Tessellate (formerly MemoryMap AI) are recorded here. The format is loosely
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
project follows a "waves and phases" development history (see the milestones
below). Versioning is `0.x` while the app stabilises.

- CI red on 1f126817 fixed at the cause: money totals read a figure after "and" as the next clause's ("$84 on groceries this week and $35 on fuel", gold 15); the Ask focus line names a note through `composer_frame.note_title` only (f13); the install notice and the no-AI status line say their longer text as `aria-description` (L-ui-modernisation-600 keeps titles short); the board's picture refusals sit in `wbPictureRefusal`; the surface template is back under its budget; vendor provenance regenerated for the Phosphor subset.
- Maps: a map built through the nodes route (the agent, an import) opens laid out when its topics are stacked on each other, once, with no undo step; a free map is left alone (L-mindmap-45).
