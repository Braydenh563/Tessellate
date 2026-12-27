"""A pytest plugin for a runner with nobody at it: Windows' message box answers itself and prints its words.

The launcher says what stops a start in a native box, and a test that walks that path waited on it for ever
(Device checks run 52067758943, `reliable-lock`)."""

import ctypes
import sys

if sys.platform == "win32":

    def _answered(_window, words, *_rest) -> int:
        print(f"message box: {words}", flush=True)
        return 1

    ctypes.windll.user32.MessageBoxW = _answered
