"""Outlook's names for time zones, and the one reader of a calendar file's `TZID`.

The table is Unicode CLDR `common/supplemental/windowsZones.xml` (tzdata 2021a), the "001" (default) zone of each
Windows name with the words of its comment, under the Unicode License v3 (docs/THIRD_PARTY.md). A name this cannot
place is None: the event is said to be unreadable, never put in a guessed zone. A name of the file's own ("Customized
Time Zone") is worked out from the VTIMEZONE block the file carries for it (`written_zones`).
"""

from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta, timezone, tzinfo
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from tessellate.ai import recognise_rules

#: Windows name: (IANA zone, the words of the display name after its "(UTC+..)").
WINDOWS: dict[str, tuple[str, str]] = {
    "Dateline Standard Time": ("Etc/GMT+12", "International Date Line West"),
    "UTC-11": ("Etc/GMT+11", "Coordinated Universal Time-11"),
    "Aleutian Standard Time": ("America/Adak", "Aleutian Islands"),
    "Hawaiian Standard Time": ("Pacific/Honolulu", "Hawaii"),
    "Marquesas Standard Time": ("Pacific/Marquesas", "Marquesas Islands"),
    "Alaskan Standard Time": ("America/Anchorage", "Alaska"),
    "UTC-09": ("Etc/GMT+9", "Coordinated Universal Time-09"),
    "Pacific Standard Time (Mexico)": ("America/Tijuana", "Baja California"),
    "UTC-08": ("Etc/GMT+8", "Coordinated Universal Time-08"),
    "Pacific Standard Time": ("America/Los_Angeles", "Pacific Time (US & Canada)"),
    "US Mountain Standard Time": ("America/Phoenix", "Arizona"),
    "Mountain Standard Time (Mexico)": ("America/Mazatlan", "Chihuahua, La Paz, Mazatlan"),
    "Mountain Standard Time": ("America/Denver", "Mountain Time (US & Canada)"),
    "British Columbia Standard Time": ("America/Vancouver", "British Columbia"),
    "Yukon Standard Time": ("America/Whitehorse", "Yukon"),
    "Alberta Standard Time": ("America/Edmonton", "Alberta"),
    "Central America Standard Time": ("America/Guatemala", "Central America"),
    "Central Standard Time": ("America/Chicago", "Central Time (US & Canada)"),
    "Easter Island Standard Time": ("Pacific/Easter", "Easter Island"),
    "Central Standard Time (Mexico)": ("America/Mexico_City", "Guadalajara, Mexico City, Monterrey"),
    "Canada Central Standard Time": ("America/Regina", "Saskatchewan"),
    "Manitoba Standard Time": ("America/Winnipeg", "Manitoba"),
    "SA Pacific Standard Time": ("America/Bogota", "Bogota, Lima, Quito, Rio Branco"),
    "Eastern Standard Time (Mexico)": ("America/Cancun", "Chetumal"),
    "Eastern Standard Time": ("America/New_York", "Eastern Time (US & Canada)"),
    "Haiti Standard Time": ("America/Port-au-Prince", "Haiti"),
    "Cuba Standard Time": ("America/Havana", "Havana"),
    "US Eastern Standard Time": ("America/Indianapolis", "Indiana (East)"),
    "Turks And Caicos Standard Time": ("America/Grand_Turk", "Turks and Caicos"),
    "Paraguay Standard Time": ("America/Asuncion", "Asuncion"),
    "Atlantic Standard Time": ("America/Halifax", "Atlantic Time (Canada)"),
    "Venezuela Standard Time": ("America/Caracas", "Caracas"),
    "Central Brazilian Standard Time": ("America/Cuiaba", "Cuiaba"),
    "SA Western Standard Time": ("America/La_Paz", "Georgetown, La Paz, Manaus, San Juan"),
    "Pacific SA Standard Time": ("America/Santiago", "Santiago"),
    "Newfoundland Standard Time": ("America/St_Johns", "Newfoundland"),
    "Tocantins Standard Time": ("America/Araguaina", "Araguaina"),
    "E. South America Standard Time": ("America/Sao_Paulo", "Brasilia"),
    "SA Eastern Standard Time": ("America/Cayenne", "Cayenne, Fortaleza"),
    "Argentina Standard Time": ("America/Buenos_Aires", "City of Buenos Aires"),
    "Greenland Standard Time": ("America/Godthab", "Greenland"),
    "Montevideo Standard Time": ("America/Montevideo", "Montevideo"),
    "Magallanes Standard Time": ("America/Punta_Arenas", "Punta Arenas"),
    "Saint Pierre Standard Time": ("America/Miquelon", "Saint Pierre and Miquelon"),
    "Bahia Standard Time": ("America/Bahia", "Salvador"),
    "UTC-02": ("Etc/GMT+2", "Coordinated Universal Time-02"),
    "Azores Standard Time": ("Atlantic/Azores", "Azores"),
    "Cape Verde Standard Time": ("Atlantic/Cape_Verde", "Cabo Verde Is."),
    "UTC": ("Etc/UTC", "Coordinated Universal Time"),
    "GMT Standard Time": ("Europe/London", "Dublin, Edinburgh, Lisbon, London"),
    "Greenwich Standard Time": ("Atlantic/Reykjavik", "Monrovia, Reykjavik"),
    "Sao Tome Standard Time": ("Africa/Sao_Tome", "Sao Tome"),
    "Morocco Standard Time": ("Africa/Casablanca", "Casablanca"),
    "W. Europe Standard Time": ("Europe/Berlin", "Amsterdam, Berlin, Bern, Rome, Stockholm, Vienna"),
    "Central Europe Standard Time": ("Europe/Budapest", "Belgrade, Bratislava, Budapest, Ljubljana, Prague"),
    "Romance Standard Time": ("Europe/Paris", "Brussels, Copenhagen, Madrid, Paris"),
    "Central European Standard Time": ("Europe/Warsaw", "Sarajevo, Skopje, Warsaw, Zagreb"),
    "W. Central Africa Standard Time": ("Africa/Lagos", "West Central Africa"),
    "Jordan Standard Time": ("Asia/Amman", "Amman"),
    "GTB Standard Time": ("Europe/Bucharest", "Athens, Bucharest"),
    "Middle East Standard Time": ("Asia/Beirut", "Beirut"),
    "Egypt Standard Time": ("Africa/Cairo", "Cairo"),
    "E. Europe Standard Time": ("Europe/Chisinau", "Chisinau"),
    "Syria Standard Time": ("Asia/Damascus", "Damascus"),
    "West Bank Standard Time": ("Asia/Hebron", "Gaza, Hebron"),
    "South Africa Standard Time": ("Africa/Johannesburg", "Harare, Pretoria"),
    "FLE Standard Time": ("Europe/Kiev", "Helsinki, Kyiv, Riga, Sofia, Tallinn, Vilnius"),
    "Israel Standard Time": ("Asia/Jerusalem", "Jerusalem"),
    "South Sudan Standard Time": ("Africa/Juba", "Juba"),
    "Kaliningrad Standard Time": ("Europe/Kaliningrad", "Kaliningrad"),
    "Sudan Standard Time": ("Africa/Khartoum", "Khartoum"),
    "Libya Standard Time": ("Africa/Tripoli", "Tripoli"),
    "Namibia Standard Time": ("Africa/Windhoek", "Windhoek"),
    "Arabic Standard Time": ("Asia/Baghdad", "Baghdad"),
    "Turkey Standard Time": ("Europe/Istanbul", "Istanbul"),
    "Arab Standard Time": ("Asia/Riyadh", "Kuwait, Riyadh"),
    "Belarus Standard Time": ("Europe/Minsk", "Minsk"),
    "Russian Standard Time": ("Europe/Moscow", "Moscow, St. Petersburg"),
    "E. Africa Standard Time": ("Africa/Nairobi", "Nairobi"),
    "Iran Standard Time": ("Asia/Tehran", "Tehran"),
    "Arabian Standard Time": ("Asia/Dubai", "Abu Dhabi, Muscat"),
    "Astrakhan Standard Time": ("Europe/Astrakhan", "Astrakhan, Ulyanovsk"),
    "Azerbaijan Standard Time": ("Asia/Baku", "Baku"),
    "Russia Time Zone 3": ("Europe/Samara", "Izhevsk, Samara"),
    "Mauritius Standard Time": ("Indian/Mauritius", "Port Louis"),
    "Saratov Standard Time": ("Europe/Saratov", "Saratov"),
    "Georgian Standard Time": ("Asia/Tbilisi", "Tbilisi"),
    "Volgograd Standard Time": ("Europe/Volgograd", "Volgograd"),
    "Caucasus Standard Time": ("Asia/Yerevan", "Yerevan"),
    "Afghanistan Standard Time": ("Asia/Kabul", "Kabul"),
    "West Asia Standard Time": ("Asia/Tashkent", "Ashgabat, Tashkent"),
    "Ekaterinburg Standard Time": ("Asia/Yekaterinburg", "Ekaterinburg"),
    "Pakistan Standard Time": ("Asia/Karachi", "Islamabad, Karachi"),
    "Qyzylorda Standard Time": ("Asia/Qyzylorda", "Qyzylorda"),
    "India Standard Time": ("Asia/Calcutta", "Chennai, Kolkata, Mumbai, New Delhi"),
    "Sri Lanka Standard Time": ("Asia/Colombo", "Sri Jayawardenepura"),
    "Nepal Standard Time": ("Asia/Katmandu", "Kathmandu"),
    "Central Asia Standard Time": ("Asia/Bishkek", "Astana"),
    "Bangladesh Standard Time": ("Asia/Dhaka", "Dhaka"),
    "Omsk Standard Time": ("Asia/Omsk", "Omsk"),
    "Myanmar Standard Time": ("Asia/Rangoon", "Yangon (Rangoon)"),
    "SE Asia Standard Time": ("Asia/Bangkok", "Bangkok, Hanoi, Jakarta"),
    "Altai Standard Time": ("Asia/Barnaul", "Barnaul, Gorno-Altaysk"),
    "W. Mongolia Standard Time": ("Asia/Hovd", "Hovd"),
    "North Asia Standard Time": ("Asia/Krasnoyarsk", "Krasnoyarsk"),
    "N. Central Asia Standard Time": ("Asia/Novosibirsk", "Novosibirsk"),
    "Tomsk Standard Time": ("Asia/Tomsk", "Tomsk"),
    "China Standard Time": ("Asia/Shanghai", "Beijing, Chongqing, Hong Kong, Urumqi"),
    "North Asia East Standard Time": ("Asia/Irkutsk", "Irkutsk"),
    "Singapore Standard Time": ("Asia/Singapore", "Kuala Lumpur, Singapore"),
    "W. Australia Standard Time": ("Australia/Perth", "Perth"),
    "Taipei Standard Time": ("Asia/Taipei", "Taipei"),
    "Ulaanbaatar Standard Time": ("Asia/Ulaanbaatar", "Ulaanbaatar"),
    "Aus Central W. Standard Time": ("Australia/Eucla", "Eucla"),
    "Transbaikal Standard Time": ("Asia/Chita", "Chita"),
    "Tokyo Standard Time": ("Asia/Tokyo", "Osaka, Sapporo, Tokyo"),
    "North Korea Standard Time": ("Asia/Pyongyang", "Pyongyang"),
    "Korea Standard Time": ("Asia/Seoul", "Seoul"),
    "Yakutsk Standard Time": ("Asia/Yakutsk", "Yakutsk"),
    "Cen. Australia Standard Time": ("Australia/Adelaide", "Adelaide"),
    "AUS Central Standard Time": ("Australia/Darwin", "Darwin"),
    "E. Australia Standard Time": ("Australia/Brisbane", "Brisbane"),
    "AUS Eastern Standard Time": ("Australia/Sydney", "Canberra, Melbourne, Sydney"),
    "West Pacific Standard Time": ("Pacific/Port_Moresby", "Guam, Port Moresby"),
    "Tasmania Standard Time": ("Australia/Hobart", "Hobart"),
    "Vladivostok Standard Time": ("Asia/Vladivostok", "Vladivostok"),
    "Lord Howe Standard Time": ("Australia/Lord_Howe", "Lord Howe Island"),
    "Bougainville Standard Time": ("Pacific/Bougainville", "Bougainville Island"),
    "Russia Time Zone 10": ("Asia/Srednekolymsk", "Chokurdakh"),
    "Magadan Standard Time": ("Asia/Magadan", "Magadan"),
    "Norfolk Standard Time": ("Pacific/Norfolk", "Norfolk Island"),
    "Sakhalin Standard Time": ("Asia/Sakhalin", "Sakhalin"),
    "Central Pacific Standard Time": ("Pacific/Guadalcanal", "Solomon Is., New Caledonia"),
    "Russia Time Zone 11": ("Asia/Kamchatka", "Anadyr, Petropavlovsk-Kamchatsky"),
    "New Zealand Standard Time": ("Pacific/Auckland", "Auckland, Wellington"),
    "UTC+12": ("Etc/GMT-12", "Coordinated Universal Time+12"),
    "Fiji Standard Time": ("Pacific/Fiji", "Fiji"),
    "Chatham Islands Standard Time": ("Pacific/Chatham", "Chatham Islands"),
    "UTC+13": ("Etc/GMT-13", "Coordinated Universal Time+13"),
    'Tonga Standard Time': ('Pacific/Tongatapu', "Nuku'alofa"),
    "Samoa Standard Time": ("Pacific/Apia", "Samoa"),
    "Line Islands Standard Time": ("Pacific/Kiritimati", "Kiritimati Island"),
}

_BY_DISPLAY = {shown.casefold(): zone for zone, shown in WINDOWS.values() if shown}


def _iana(name: str) -> ZoneInfo | None:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return None


#: "GMT+01:00", "UTC-0330": a zone that is only its distance from UTC.
_FIXED = re.compile(r"(?:GMT|UTC)([+-])(\d{1,2})(?::?(\d\d))?")


@lru_cache(maxsize=256)
def zone_named(tzid: str) -> tzinfo | None:
    """An IANA name (with or without a "/mozilla.org/.../" prefix), a Windows name, Outlook's "(UTC-05:00) ..." one,
    or a file's own zone as `zone_key` wrote it."""
    name = tzid.strip().strip('"')
    if name.startswith(_CUSTOM):
        return _custom(name)
    if name.casefold() == "tzone://microsoft/utc":
        return ZoneInfo("Etc/UTC")
    if fixed := _FIXED.fullmatch(name):
        offset = timedelta(hours=int(fixed[2]), minutes=int(fixed[3] or 0))
        return timezone(-offset if fixed[1] == "-" else offset) if offset < timedelta(hours=24) else None
    if name in WINDOWS:
        return _iana(WINDOWS[name][0])
    shown = _BY_DISPLAY.get(re.sub(r"^\((?:UTC|GMT)[^)]*\)\s*", "", name).casefold()) if name.startswith("(") else None
    if shown:
        return _iana(shown)
    parts = name.strip("/").split("/")
    #: A vendor's prefix before the zone: the last two or three parts are the IANA name.
    tails = ["/".join(parts[-3:]), "/".join(parts[-2:])] if name.startswith("/") else [name]
    return next((zone for tail in tails if (zone := _iana(tail)) is not None), None)


_CODES = recognise_rules._WEEKDAY_CODES


class _Written(tzinfo):
    """A file's own VTIMEZONE: each change of the clock once a year on the nth (or last) weekday of a month, which is
    what calendars write; or one offset all year. Worked out by arithmetic, so no rule in a file is ever walked."""

    def __init__(self, changes: tuple) -> None:
        super().__init__()
        #: (month, which weekday of it or -1, the weekday, the time of day, the offset from then on)
        self.changes = changes

    def __str__(self) -> str:
        """Its `zone_key`: each change as month, which, weekday, hour, minute and the offset in minutes."""
        return _CUSTOM + "_".join(".".join(map(str, (*change[:3], *change[3], change[4] // timedelta(minutes=1))))
                                  for change in self.changes)

    def _on(self, year: int, change: tuple) -> datetime:
        month, which, weekday, at, _ = change
        first, length = calendar.monthrange(year, month)
        days = range(1 + (weekday - first) % 7, length + 1, 7)
        return datetime(year, month, days[-1 if which < 0 else which - 1], *at)

    def utcoffset(self, moment):  # noqa: ANN001, ANN201
        if len(self.changes) == 1:
            return self.changes[0][4]
        wall = moment.replace(tzinfo=None)
        passed = [(self._on(wall.year, change), change[4]) for change in self.changes]
        #: Before this year's first change, the last one of the year before still holds.
        return max((one for one in passed if one[0] <= wall), default=max(passed))[1]

    def dst(self, moment):  # noqa: ANN001, ANN201
        return timedelta(0)

    def tzname(self, moment):  # noqa: ANN001, ANN201
        return None

    def fromutc(self, moment):  # noqa: ANN001, ANN201
        for offset in (change[4] for change in self.changes):
            wall = moment + offset
            if self.utcoffset(wall) == offset:
                return wall
        return moment + self.utcoffset(moment)


_CUSTOM = "Custom-"


def _custom(key: str) -> _Written | None:
    """A file's own zone back from its key; None for anything that is not one."""
    changes = []
    for part in key.removeprefix(_CUSTOM).split("_"):
        found = re.fullmatch(r"(\d\d?)\.(-1|[1-4])\.([0-6])\.(\d\d?)\.(\d\d?)\.(-?\d{1,4})", part)
        if not found:
            return None
        month, which, weekday, hour, minute, offset = map(int, found.groups())
        if not (1 <= month <= 12 and hour < 24 and minute < 60 and abs(offset) < 1440):
            return None
        changes.append((month, which, weekday, (hour, minute), timedelta(minutes=offset)))
    return _Written(tuple(changes)) if len(changes) <= 2 else None


def zone_key(zone: tzinfo) -> str:
    """The name a zone is kept by (`Reminder.repeat_zone`) and written by (`TZID`), which `zone_named` reads back."""
    if isinstance(zone, ZoneInfo):
        return zone.key
    if isinstance(zone, _Written):
        return str(zone)
    minutes = zone.utcoffset(None) // timedelta(minutes=1)
    return f"UTC{'-' if minutes < 0 else '+'}{abs(minutes) // 60:02d}{abs(minutes) % 60:02d}" if minutes else "UTC"


def series_zone(kept: str | None, mine):  # noqa: ANN001, ANN201
    """The clock a repeat is counted on: the zone kept with it, else the person's (`mine`)."""
    return (zone_named(kept) if kept else None) or mine


@lru_cache(maxsize=256)
def named_like(kept: str, hour: int, minute: int, year: int) -> str | None:
    """The place whose clock reads as the kept zone's at this time of day, every day of ten years from `year`; None
    where no place does. For a calendar page that takes a named zone only."""
    zone = zone_named(kept)
    walls = [datetime(year, 1, 1, hour, minute) + timedelta(days=day) for day in range(3653)]
    for name, _ in WINDOWS.values():
        place = _iana(name)
        if place and all(wall.replace(tzinfo=place).utcoffset() == wall.replace(tzinfo=zone).utcoffset() for wall in walls):
            return name
    return None


def zone_words(kept: str) -> str:
    """"New York time", for a repeat that keeps another zone."""
    if kept.startswith(_CUSTOM):
        return "another zone's time"
    if fixed := _FIXED.fullmatch(kept):
        return f"UTC{fixed[1]}{int(fixed[2]):02d}:{fixed[3] or '00'} time"
    place = kept.rsplit("/", 1)[-1].replace("_", " ")
    return f"{place} time"


def _offset(value: str) -> timedelta:
    found = re.fullmatch(r"([+-])(\d\d)(\d\d)(?:\d\d)?", value.strip())
    offset = timedelta(hours=int(found[2]), minutes=int(found[3])) if found else None
    if offset is None or offset >= timedelta(hours=24):
        raise ValueError("not an offset")
    return -offset if found[1] == "-" else offset


def _change(part: dict[str, str]) -> tuple:
    """One STANDARD or DAYLIGHT block; ValueError for a rule that is not once a year on a weekday of a month."""
    offset = _offset(part.get("TZOFFSETTO", ""))
    if "RRULE" not in part:
        return (1, 1, 0, (0, 0), offset)
    rule = dict(piece.partition("=")[::2] for piece in part["RRULE"].upper().split(";"))
    day = re.fullmatch(r"(-1|\+?[1-4])(MO|TU|WE|TH|FR|SA|SU)", rule.get("BYDAY", ""))
    month = rule.get("BYMONTH", "")
    if rule.get("FREQ") != "YEARLY" or not day or not month.isdigit() or not 1 <= int(month) <= 12:
        raise ValueError("not a yearly change")
    start = datetime.strptime(part.get("DTSTART", "").strip(), "%Y%m%dT%H%M%S")
    return (int(month), int(day[1]), _CODES.index(day[2]), (start.hour, start.minute), offset)


def _written(parts: list[dict[str, str]]) -> _Written | None:
    """The zone of one VTIMEZONE: its yearly changes still running (no UNTIL), else its one offset."""
    try:
        running = [part for part in parts if "RRULE" in part and "UNTIL=" not in part["RRULE"].upper()]
        if not running:
            running = [max(parts, key=lambda part: part.get("DTSTART", ""))]
            running = [{key: value for key, value in running[0].items() if key != "RRULE"}]
        if len(running) > 2:
            return None
        return _Written(tuple(_change(part) for part in running))
    except ValueError:
        return None


def _blocks(lines):  # noqa: ANN001, ANN202
    """(TZID, its STANDARD and DAYLIGHT parts) for each VTIMEZONE in a file's (name, value) pairs."""
    name, parts, part = None, None, None
    for key, value in lines:
        word = value.strip().upper()
        if key == "BEGIN" and word == "VTIMEZONE":
            name, parts, part = None, [], None
        elif parts is None:
            continue
        elif word in ("STANDARD", "DAYLIGHT") and key in ("BEGIN", "END"):
            if key == "BEGIN":
                part = {}
            elif part is not None:
                parts.append(part)
                part = None
        elif key == "END" and word == "VTIMEZONE":
            yield name, parts
            parts = None
        elif part is not None:
            part[key] = value
        elif key == "TZID":
            name = value.strip()


def written_zones(lines) -> dict[str, tzinfo]:  # noqa: ANN001
    """The zones a file describes itself, by TZID; `lines` are its (name, value) pairs in order."""
    return {name: zone for name, parts in _blocks(lines) if name and parts and (zone := _written(parts))}
