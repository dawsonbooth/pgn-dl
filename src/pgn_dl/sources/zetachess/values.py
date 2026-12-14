"""Checking the values ZetaChess's app works with.

The app's material comes two ways, compiled into its script (read by
``bundle.py``) and from its API, and both are plain data: objects, lists,
strings, numbers and booleans. Each value is checked for the shape the app
gives it before anything is built from it, and one in another shape fails,
naming what it was: a guess would put wrong text or positions in files a later
run treats as done. So a value the app always has is required, and a missing
one (a renamed key, say) fails rather than leaving its part out of the file.
Only what the app itself may leave out is optional.

Text the app shows is looked up in the English table (``english``) unstripped,
as the app does, and stripped after.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class Unreadable(ValueError):
    """A value from ZetaChess that is not in the shape the app gives it."""


def obj(value: Any, what: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise Unreadable(f"{what} is not an object")
    return value


def _list(value: Any, what: str) -> list[Any]:
    if value is None:
        raise Unreadable(f"{what} are missing")
    if not isinstance(value, list):
        raise Unreadable(f"{what} are not a list")
    return value


def objects(value: Any, what: str) -> list[dict[str, Any]]:
    """A list of objects; ``what`` names them in the plural."""
    return [obj(item, f"one of {what}") for item in _list(value, what)]


def string(value: Any, what: str, english: Callable[[str], str] | None = None) -> str:
    """``value`` stripped, failing unless it is a string, which may be empty."""
    if not isinstance(value, str):
        raise Unreadable(f"{what} is not text")
    return (english(value) if english else value).strip()


def text(value: Any, what: str, english: Callable[[str], str] | None = None) -> str:
    """``value`` stripped, failing unless it is a string with text in it."""
    if not isinstance(value, str) or not value.strip():
        raise Unreadable(f"{what} is not text")
    return string(value, what, english)


def optional_text(
    value: Any, what: str, english: Callable[[str], str] | None = None
) -> str:
    """Text, or ``""`` for a value left out or empty."""
    return "" if value is None else string(value, what, english)


def texts(
    value: Any, what: str, english: Callable[[str], str] | None = None
) -> tuple[str, ...]:
    """A list of text; ``what`` names them in the plural."""
    return tuple(text(item, f"one of {what}", english) for item in _list(value, what))


def optional_texts(value: Any, what: str) -> tuple[str, ...]:
    """A list of text, or ``()`` for a value left out."""
    return () if value is None else texts(value, what)


def optional_arrows(value: Any, what: str) -> tuple[list[Any], ...]:
    """Arrows as ``[from, to, tone]`` lists, or ``()`` for a value left out."""
    if value is None:
        return ()
    if not isinstance(value, list) or not all(
        isinstance(arrow, list) and len(arrow) == 3 for arrow in value
    ):
        raise Unreadable(f"{what} are not [from, to, tone] lists")
    return tuple(value)


def integer(value: Any, what: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise Unreadable(f"{what} is not a whole number")
    return value
