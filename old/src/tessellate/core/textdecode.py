"""One way to read a text file somebody saved, whatever their editor wrote."""

from __future__ import annotations


def decode(data: bytes) -> tuple[str, str]:
    """(text, encoding used): "utf-8", "utf-16" (with its BOM) or "windows-1252".

    Windows-1252 is what Notepad and Excel wrote for years, and read as UTF-8
    each accented letter and dash became "�". It is taken only when the high
    bytes are mostly *not* UTF-8: a UTF-8 log with one bad byte stays UTF-8,
    with that one byte shown as "�", rather than every accent turning to two
    wrong characters.
    """
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace"), "utf-16"
    text = data.decode("utf-8-sig", errors="replace")
    bad = text.count("\ufffd") - data.count("\ufffd".encode())
    if bad:
        good = sum(1 for char in text if char > "\x7f") - text.count("\ufffd")
        if bad > good:
            try:
                return data.decode("cp1252"), "windows-1252"
            except UnicodeDecodeError:  # five bytes mean nothing there: not that either
                pass
    return text, "utf-8"
