"""A password's rules and its hash: what a new one must be, how one is stored and matched.

Here rather than with the routes so the first-launch seeding (`core/first_password.py`) reads the same
rules without reaching up into `api`. Who may try one, and how often, stays with the routes.
"""

from __future__ import annotations

import base64
import hashlib

import bcrypt

from tessellate.core import limits

#: bcrypt reads at most 72 bytes, and bcrypt 5 raises past that instead of
#: truncating: a long passphrase (or 25 emoji) was a 500 at setup, unlock
#: and change (SEC-09). A longer password is pre-hashed to a fixed 54 bytes
#: first. No marker is stored: which form a hash took follows from the
#: candidate's own length, and every hash made before this change was of a
#: password of 72 bytes or fewer (bcrypt 5 refused anything longer), so
#: those verify exactly as before.
_BCRYPT_MAX_BYTES = 72


def _bcrypt_input(password: str) -> bytes:
    raw = password.encode()
    if len(raw) <= _BCRYPT_MAX_BYTES:
        return raw
    # PBKDF2 rather than a bare digest: the input is a password, and a fast
    # hash in front of bcrypt reads to a scanner (CodeQL, py/weak-sensitive-
    # data-hashing) as the password's only hash. A fixed salt is right here:
    # this only fits the input to bcrypt's 72 bytes, bcrypt salts the result.
    # The salt keeps the app's old name for good, through the rename to
    # Tessellate: a new one would fail every stored long password.
    return b"mm-pbkdf2:" + base64.b64encode(hashlib.pbkdf2_hmac("sha256", raw, b"memorymap-bcrypt-input", 10_000))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_bcrypt_input(password), bcrypt.gensalt()).decode()


def password_matches(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_bcrypt_input(password), password_hash.encode())
    except ValueError:
        return False  # a malformed stored hash opens nothing


#: **The floor for a new password** (SEC-17, audit 2026-10-05). The bcrypt
#: hash and the scrypt-wrapped key both live in the database file, so a
#: stolen copy or backup is guessed offline at whatever speed the thief's
#: machine has, and the old four-character floor (a PIN) falls in minutes.
#: Eight for every new password, at setup and change; one set before this
#: keeps working, so the floor never locks anyone out of their own notes.
NEW_PASSWORD_MIN_CHARS = limits.PASSWORD_MIN

_COMMON_PASSWORDS = frozenset({
    "password", "password1", "password123", "passw0rd", "12345678", "123456789",
    "1234567890", "87654321", "11111111", "00000000", "qwertyuiop", "qwerty123",
    "iloveyou", "letmein1", "welcome1", "sunshine", "princess", "football",
    "baseball", "dragon12", "monkey12", "trustno1", "abc12345", "admin123",
    "memorymap", "notebook", "changeme",
})
_RUNS = ("abcdefghijklmnopqrstuvwxyz", "01234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm")


def new_password_problem(password: str) -> str | None:
    """Why a new password is refused, or None."""
    if len(password) < NEW_PASSWORD_MIN_CHARS:
        return f"Use at least {NEW_PASSWORD_MIN_CHARS} characters for a new password."
    if not password.strip():
        return "A password cannot be only spaces."
    return None


def password_warning(password: str) -> str | None:
    """A sentence when an allowed password is still easy to guess, else None.

    Deliberately small: common choices, one character repeated, a run along
    the alphabet, the digits or a keyboard row, and short ones made of a
    single kind of character. Not a rule, a warning: the person decides.
    """
    lowered = password.lower()
    kinds = sum(
        (
            any(c.islower() for c in password),
            any(c.isupper() for c in password),
            any(c.isdigit() for c in password),
            any(not c.isalnum() for c in password),
        )
    )
    weak = (
        lowered in _COMMON_PASSWORDS
        or len(set(lowered)) <= 2
        or any(lowered in run or lowered in run[::-1] for run in _RUNS)
        or (len(password) < 12 and kinds <= 1)
    )
    if not weak:
        return None
    return (
        "This password is easy to guess. Someone with a copy of your notebook "
        "file could try guesses offline, so a longer one, or three or four "
        "unrelated words, keeps private notes much safer."
    )
