"""The kinds of row `sync_rows` carries (L-general-3191), in the order they are read."""

from tessellate.entry.sync_bookmarks import Bookmarks
from tessellate.entry.sync_reminders import Reminders

KINDS = (Reminders(), Bookmarks())
