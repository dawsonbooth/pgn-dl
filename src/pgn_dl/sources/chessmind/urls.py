"""ChessMind URLs: which pages a command owns, and what a target names.

An opening's URL may have a language prefix (/es, /fr, ...); its course is read
in English all the same.
"""

from __future__ import annotations

import re

from ...core.extractor import WholeSection

#: The app also names a course with underscores (alien_gambit).
SLUG = r"[a-z0-9]+(?:[-_][a-z0-9]+)*"
HOST = r"https?://(?:www\.)?chessmind\.ai(?:/[a-z]{2})?"


def under(path: str) -> re.Pattern[str]:
    """The URL pattern of ``path`` and the pages under it."""
    return re.compile(rf"^{HOST}/{path}(?:[/?#]|$)", re.IGNORECASE)


def slug_from(target: str, path: str, noun: str) -> str:
    """The slug in a target: the URL of a page under ``path``, or the slug.

    A course's URL may end in a mode (``/learn``, ``/practice``). ``/puzzles``
    and ``/video`` do not show the course's lines, and are refused. The URL of
    ``path`` itself raises ``WholeSection``, as does ``all``, the API's name for
    the list of courses.
    """
    cleaned = target.strip().split("#", 1)[0].split("?", 1)[0]
    pattern = (
        rf"^(?:{HOST}/{path}(?:/(?P<url>{SLUG})(?:/(?!puzzles|video)[a-z-]+)?)?/?"
        rf"|(?P<bare>{SLUG}))$"
    )
    m = re.match(pattern, cleaned, re.IGNORECASE)
    if m is None:
        raise ValueError(f"could not read a ChessMind {noun} from {target!r}")
    slug = (m.group("url") or m.group("bare") or "all").lower()
    if slug == "all":
        raise WholeSection(
            f"{target!r} is the list of {noun}s; give one {noun}'s URL or slug"
        )
    return slug
