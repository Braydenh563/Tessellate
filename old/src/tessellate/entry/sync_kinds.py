"""The kinds of row `sync_rows` carries (L-general-3191), in the order they are read."""

from tessellate.entry.sync_bookmarks import Bookmarks
from tessellate.entry.sync_chats import Chats
from tessellate.entry.sync_goals import Goals
from tessellate.entry.sync_media import Media, Recordings
from tessellate.entry.sync_people import Contacts
from tessellate.entry.sync_reminders import Reminders

KINDS = (Reminders(), Bookmarks(), Media(), Recordings(), Contacts(), Goals(), Chats())
